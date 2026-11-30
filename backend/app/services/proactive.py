"""Bounded, reproducible suggestions from the current workspace's saved evidence."""
from collections import defaultdict
from app.services import topics as taxonomy, curriculum
from app.services.topics import terms
from datetime import datetime, timezone
from uuid import UUID
import hashlib
import json
import re

from sqlalchemy import Integer, event, func, select, update
from sqlalchemy.orm import Session

from app.models import Chunk, Conversation, Document, Memory, MemoryLink, MemorySettings, Message, Project
from app.models.proactive import InsightBatch, IntelligenceControls
from app.services.records import DEFAULT_WORKSPACE_ID as WORKSPACE

def active_memories(statement):
    now = datetime.now(timezone.utc)
    return statement.where(Memory.active.is_(True),
                           (Memory.expires_at.is_(None) | (Memory.expires_at > now)))


@event.listens_for(Session, "after_flush")
def invalidate_changed_sources(session, flush_context):
    tracked = (Document, Conversation, Message, Chunk, Memory, MemoryLink, Project, MemorySettings, IntelligenceControls)
    if any(isinstance(row, tracked) for group in (session.new, session.dirty, session.deleted) for row in group):
        session.connection().execute(update(InsightBatch).where(InsightBatch.workspace_id == WORKSPACE)
                                     .values(fingerprint="", cards=[]))


def source(kind, identifier, title, excerpt, when, project, **extra):
    return {"kind": kind, "id": str(identifier), "title": title[:160], "excerpt": excerpt[:650],
            "date": when.isoformat(), "project": str(project or ""), **extra}


def scoped(statement, model, project):
    statement = statement.where(model.workspace_id == WORKSPACE)
    return statement.where(model.project_id == project) if project else statement


def snapshot(db, project, controls, allow_memory):
    records = []
    if allow_memory:
        statement = active_memories(scoped(select(Memory), Memory, project))
        for m in db.scalars(statement.order_by(Memory.updated_at.desc(), Memory.id).limit(120)):
            if m.category == "preference" and not controls.personalized:
                continue
            records.append(source("memory", m.id, m.subject or m.content[:85], m.content, m.created_at,
                                  m.project_id, category=m.category, priority=m.importance, pinned=m.pinned))
    # Sample the start, middle and end. SQL slices keep long PDFs out of the worker's heap.
    text = Document.extracted_text
    middle = func.cast(func.length(text) / 2, Integer)
    statement = scoped(select(Document.id, Document.original_filename, Document.created_at, Document.project_id,
                       func.length(text), func.substr(text, 1, 1000), func.substr(text, middle, 650),
                       func.substr(text, func.length(text) - 649, 650)), Document, project).where(Document.status == "completed")
    for identifier, title, when, space, size, first, mid, last in db.execute(
            statement.order_by(Document.created_at.desc(), Document.id).limit(60)):
        records.append(source("document", identifier, title, first or "", when, space))
        if (size or 0) > 1300:
            for region, excerpt in (("middle", mid), ("end", last)):
                if excerpt:
                    records.append(source("document", identifier, title, excerpt, when, space, region=region))
    from app.ai.chunking import units
    from app.services.intelligence import source as chunk_source
    from sqlalchemy.orm import load_only
    statement = scoped(select(Chunk,Document).join(Document,Chunk.document_id==Document.id), Document, project)
    sample = statement.where(Document.status=="completed").options(load_only(Chunk.position,Chunk.page,Chunk.start,Chunk.end),
        load_only(Document.original_filename,Document.created_at,Document.project_id,Document.extracted_text,Document.extraction_metadata))
    current_id, pages = None, {}
    for chunk, doc in db.execute(sample.order_by(Chunk.position, Document.created_at.desc(), Chunk.id).limit(40)):
        if doc.id != current_id:
            current_id, pages = doc.id, units(doc)
        hit = chunk_source(doc, chunk, pages)
        records.append(source("document", doc.id, doc.original_filename, hit["excerpt"], doc.created_at,
                              doc.project_id, region="chunk", chunk=chunk.position, page=chunk.page))
    statement = scoped(select(Message, Conversation).join(Conversation), Conversation, project)
    for msg, chat in db.execute(statement.where(Message.role == "user").order_by(Message.created_at.desc(), Message.id).limit(80)):
        records.append(source("conversation", chat.id, chat.title, msg.content, msg.created_at, chat.project_id,
                              message_id=str(msg.id)))
    projects = select(Project).where(Project.workspace_id == WORKSPACE)
    if project:
        projects = projects.where(Project.id == project)
    for p in db.scalars(projects.order_by(Project.updated_at.desc(), Project.id).limit(30)):
        records.append(source("project", p.id, p.name, p.description, p.created_at, p.id))
    by_id = {r["id"]: r for r in records if r["kind"] == "memory"}
    ids = [UUID(i) for i in by_id]
    links = []
    if ids:
        for link in db.scalars(select(MemoryLink).where(MemoryLink.from_id.in_(ids),
                MemoryLink.to_id.in_(ids)).order_by(MemoryLink.id).limit(150)):
            left, right = by_id[str(link.from_id)], by_id[str(link.to_id)]
            if left["project"] == right["project"]:
                links.append((left, right, link.relation, link.evidence or "", link.inferred))
    return records, links


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def generate(records, links):
    cards = {}
    now = datetime.now(timezone.utc).isoformat()

    def add(category, title, description, refs, action, priority, inference=False):
        key = digest([category, title, sorted({r["id"] for r in refs})])
        cards[key] = dict(id=key, category=category, title=title, description=description,
                          sources=refs[:4], action=action, importance=priority,
                          confidence="inferred" if inference else "recorded", created_at=now)

    for left, right, relation, evidence, inferred in links:
        add("connection", f"{left['title']} → {right['title']}", f"{relation.replace('_',' ')}. {evidence}",
            [left, right], "Explore relationship", 85, inferred)
        if relation == "contradicts":
            add("gap", f"Review conflicting accounts of {left['title']}",
                f"The recorded relationship flags contradictory information. {evidence}",
                [left, right], "Review sources", 86, inferred)
        if relation == "depends_on":
            add("gap", f"Review prerequisite: {right['title']}", "A saved dependency identifies this prerequisite. Check whether your reference covers it.",
                [right, left], "Study prerequisite", 83, True)
    boilerplate = taxonomy.boilerplate_lines(records)
    topic_groups = defaultdict(dict)
    for r in records:
        if r.get("category") == "preference":
            continue
        clean = "\n".join(line for line in r["excerpt"].splitlines() if line.strip().casefold() not in boilerplate)
        extracted = taxonomy.concepts(clean)
        for topic, (mention, passage) in extracted.items():
            topic_groups[r["project"], topic].setdefault(r["id"], dict(r, excerpt=passage, highlight=mention))
            if topic in {"Deep learning", "Neural networks", "Transformers"}:
                topic_groups[r["project"], "Deep learning architectures"].setdefault(
                    r["id"], dict(r, excerpt=passage, highlight=mention))
        if r["project"] and re.search(r"\b(todo|pending|blocked|unverified|decided|decision|failed)\b", r["excerpt"], re.I):
            add("project", f"Revisit {r['title']}", r["excerpt"], [r], "Check current status", 86, True)
        elif r["kind"] == "project":
            facts = [other for other in records if other["project"] == r["id"] and
                     other["kind"] == "memory" and other.get("category") == "project"]
            associated = [other for other in records if other["project"] == r["id"] and other["kind"] != "project"]
            if associated:
                facts = facts or associated[:2]
                description = " ".join(filter(None,[r["excerpt"], *(f["excerpt"][:180] for f in facts[:2])]))
                add("project", r["title"], description, [r,*facts[:2]], "Open project overview", 78)
        elif r["kind"] == "conversation" and re.search(r"\b(missing|need to learn|unclear|not documented)\b", r["excerpt"], re.I):
            add("gap", r["title"], "An earlier message records an open question: "+r["excerpt"][:200],
                [r], "Revisit question", 81, True)
        if r.get("pinned") or r.get("priority", 0) >= .8:
            add("review", r["title"], "This active memory is pinned or marked important.", [r], "Review memory", 75)
        elif r["kind"] == "document" and extracted and "region" not in r:
            concept, (mention, passage) = next(iter(extracted.items()))
            add("reading", r["title"], f"Revisit the passage about {concept}.",
                [dict(r, highlight=mention, excerpt=passage)], "Open document", 45)
    signatures = set()
    for (space, word), entries in sorted(topic_groups.items(), key=lambda item: (-len(item[1]), item[0][1] not in taxonomy.VOCABULARY and item[0][1] != "Deep learning architectures", item[0])):
        refs = sorted(entries.values(), key=lambda r: r["date"])
        signature = tuple(sorted(entries))
        if word == "Deep learning architectures" and len({r["highlight"].casefold() for r in refs}) < 2:
            continue
        if len(refs) < 2 or signature in signatures:
            continue
        signatures.add(signature)
        docs = [r for r in refs if r["kind"] == "document"]
        questions = [r for r in refs if r["kind"] == "conversation" and "?" in r["excerpt"]]
        if len(questions) >= 2 and not docs:
            add("gap", f"Find a reference for {word}", f"{len(questions)} conversations ask about this term. The sampled document passages offer limited coverage.",
                questions, "Investigate coverage", 80, True)
        add("theme" if len(docs)>=2 else "consolidation", f"Compare how your sources cover {word}",
            f"{len(refs)} sources in this space discuss {word}. Compare their passages to identify shared ideas and source-specific details.",
            [refs[0], *reversed(refs[1:])], "Compare references",
            65 + min(len(refs), 6) + len({r["kind"] for r in refs}) * 2
            + int(word in taxonomy.VOCABULARY) * 4 + int(bool(space)) * 2
            + int(refs[-1]["date"][:10] == now[:10]) * 2, True)
        if refs[0]["date"][:10] != refs[-1]["date"][:10]:
            add("progress", f"Revisit the timeline for {word}", f"Saved references span {refs[0]['date'][:10]} to {refs[-1]['date'][:10]}.",
                [refs[0], refs[-1]], "Compare earlier and recent work", 71)
    preferences = [r for r in records if r.get("category") == "preference"]
    for card in cards.values():
        for pref in preferences:
            if pref["project"] != card["sources"][0]["project"]:
                continue
            matches = ((card["category"] in {"review","progress"} and
                        re.search(r"\b(review|revise|revision)\b",pref["excerpt"],re.I)) or
                       (card["category"] in {"connection","theme"} and
                        re.search(r"\b(compare|comparison|connections)\b",pref["excerpt"],re.I)))
            if matches:
                card["importance"] = min(100, card["importance"] + 8)
                card["description"] += " Prioritized by your saved preference."
                card["sources"].append(pref)
                break
    return sorted(cards.values(), key=lambda c: (-c["importance"], c["id"]))[:80]


def make_steps(goal, records, links, personalized):
    mapped = curriculum.path(goal, records, personalized)
    if mapped:
        return mapped
    keywords = terms(goal)
    general_goal = re.fullmatch(r"(?:what should i (?:learn|study) next|(?:create |build )?(?:a )?roadmap based on my (?:existing )?knowledge)[?.! ]*",
                                goal.strip(), re.I) is not None
    candidates = [r for r in records if r.get("category") != "preference" and
                  (general_goal or keywords & terms(r["title"]+" "+r["excerpt"]))]
    candidates.sort(key=lambda r: (-len(keywords & terms(r["title"]+" "+r["excerpt"])), -r.get("priority", 0), r["id"]))
    selected = {}
    for row in candidates[:4]:
        for left, right, relation, _, _ in links:
            if relation == "depends_on" and row["id"] == left["id"]:
                selected.setdefault(right["id"], (right, "Saved prerequisite for "+left["title"]))
        selected.setdefault(row["id"], (row, "Selected from your saved starting knowledge" if general_goal else "Matches your learning goal"))
    steps = []
    for row, reason in list(selected.values())[:6]:
        matching = next((p for p in records if personalized and p.get("category")=="preference"
                         and p["project"]==row["project"] and re.search(r"example|practice|concise|detailed",p["excerpt"],re.I)), None)
        instruction = "Explain the source in your own words."
        if re.search(r"\b(concise|brief|short|detailed|example|practice)\b",goal,re.I):
            instruction += " Follow the format requested in your current goal."
        elif matching:
            instruction += " Apply your saved study preference: "+matching["excerpt"]
        concept = next(iter(taxonomy.concepts(row["excerpt"])), row["title"] if row["kind"] == "memory" else goal)
        steps.append(dict(title=concept, reason=reason, source=row, checkpoint=instruction,
                          objective=f"Explain {concept} using evidence from the source.",
                          prerequisite=steps[-1]["title"] if steps else None,
                          criteria="Give an accurate explanation and cite the supporting passage.",
                          practice=f"Apply {concept} to a concrete example relevant to “{goal}”.", done=False))
    return steps

