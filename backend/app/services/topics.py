"""Local topic vocabulary and exact passage selection for evidence-bearing insights."""
import os
import re

STOP = frozenset("""
a an and or but the this that it its is are was were be been being of in on to for as by at
with from than then they them their which who whom when where how what why you your he she we
our us his her i my me does do did done can could should may might will would have has had
about after before based conversation conversations document documents explain first into
knowledge learn learning more memory project recallai some there these those using uses use
notes study please information saved work works workbench test tests testing content contents
features feature general technical controlled upload uploaded sample example examples system
systems includes include includes discuss discusses introduction section overview support
important new different also need used explains contains cover covers reference references
pending conclude explains called combine build provides provide common data related process
intelligence retrieval file files page here how most following there between each within
""".split()) | {word.strip().casefold() for word in os.getenv("INSIGHT_EXTRA_STOPWORDS", "").split(",") if word.strip()}

# Only explicit synonyms share a topic. A broader family is labelled separately.
VOCABULARY = {
    "Reinforcement learning": r"reinforcement learning|\bRL\b",
    "Neural networks": r"neural networks?|\bCNNs?\b|\bRNNs?\b",
    "Transformers": r"\btransformers?\b",
    "Deep learning": r"deep learning",
    "Retrieval-augmented generation": r"retrieval[- ]augmented generation|\bRAG\b",
    "Memory systems": r"memory (?:systems?|engines?)",
    "Model evaluation": r"model evaluation|classification metrics|evaluation metrics|rag evaluation",
    "Vector search": r"vector (?:search|retrieval)|semantic search",
    "Project architecture": r"(?:project|software|system) architecture",
    "Q-learning": r"\bq[- ]learning\b",
    "Bellman equations": r"bellman equations?",
    "Markov decision processes": r"markov decision process(?:es)?|\bMDPs?\b",
    "backpropagation": r"\bbackpropagation\b",
}
PATTERNS = {key: re.compile(pattern, re.I) for key, pattern in VOCABULARY.items()}
BOILERPLATE = re.compile(r"controlled (?:technical )?test document|recallai upload|retrieval and memory testing|"
                         r"^(?:table of contents|all rights reserved|page \d+|instructions for (?:upload|testing))", re.I)
WORD = re.compile(r"[^\W\d_][\w+#-]*", re.UNICODE)


def terms(text):
    return {w.casefold() for w in WORD.findall(text) if len(w) >= 3 and w.casefold() not in STOP}


def passages(text):
    for passage in re.split(r"(?<=[.!?])\s+|[\r\n]+", text):
        if passage.strip() and not BOILERPLATE.search(passage):
            yield passage.strip()


def concepts(text):
    """Map a theme to its first exact mention and a concise, contiguous source excerpt."""
    result = {}

    def record(topic, phrase, passage, position):
        start = max(0, position - 65)
        result.setdefault(topic, (phrase, passage[start:start+220]))

    for passage in passages(text):
        for label, pattern in PATTERNS.items():
            match = pattern.search(passage)
            if match:
                record(label, match.group(), passage, match.start())
        # Unknown domains can still contribute repeated, substantive noun phrases.
        words = list(WORD.finditer(passage))
        group = []
        for match in [*words, None]:
            if match and match.group().casefold() not in STOP and len(match.group()) >= 3:
                if group and passage[group[-1].end():match.start()].strip():
                    group.clear()
                group.append(match)
                continue
            if 2 <= len(group) <= 5:
                phrase = passage[group[0].start():group[-1].end()]
                record(phrase.casefold(), phrase, passage, group[0].start())
            group = []
    return result


def boilerplate_lines(records):
    """Suppress repeated headings and procedural instructions, preserving substantive repeated claims."""
    occurrences = {}
    for record in records:
        for line in record["excerpt"].splitlines():
            line = line.strip()
            if (len(line.split()) <= 7 and not re.search(r"[.!?]", line)
                    or re.match(r"(?:upload|download|click|please|instructions?:|this document (?:is|was))\b", line, re.I)):
                occurrences.setdefault(line.casefold(), set()).add(record["id"])
    return {line for line, ids in occurrences.items() if len(ids) >= 2}


def compare(sources, links, records=()):
    rows = []
    for source in sources:
        if source.get("category") == "preference":
            continue
        passages_by_topic = {}
        for r in records:
            if r["id"] == source["id"] and r["kind"] == source["kind"]:
                passages_by_topic.update(concepts(r["excerpt"]))
        rows.append((source, passages_by_topic or concepts(source["excerpt"])))
    counts = {}
    for _, topics in rows:
        for topic in topics:
            counts[topic] = counts.get(topic, 0) + 1
    ids = {s["id"] for s, _ in rows}
    return dict(common=sorted(t for t, n in counts.items() if n > 1),
                sources=[dict(source=s, unique=sorted(t for t in topics if counts[t] == 1)[:5],
                              unique_passages=list(dict.fromkeys(topics[t][1] for t in topics if counts[t] == 1))[:2])
                         for s, topics in rows],
                relationships=[dict(left=a["title"], right=b["title"], relation=rel, evidence=quote,
                                    inferred=inferred) for a, b, rel, quote, inferred in links
                               if {a["id"], b["id"]} <= ids])

