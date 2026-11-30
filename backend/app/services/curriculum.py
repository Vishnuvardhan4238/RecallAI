"""Small, ordered study maps. Objectives and exercises are instructional suggestions."""
import re

MAPS = {
    "Reinforcement learning": [
        ("Agent and environment", "Identify observations, decisions and feedback.", "Draw one interaction loop for a robot."),
        ("State, action and reward", "Distinguish state from reward.", "Define a state space and reward for a grid world."),
        ("Policies", "Explain deterministic and stochastic policies.", "Give action probabilities for one state."),
        ("Return and discounting", "Calculate a discounted return.", "Calculate returns for rewards 1, 2 and 3 at two discount factors."),
        ("Markov decision processes", "Describe a transition model and the Markov assumption.", "Specify a three-state MDP and one transition table."),
        ("Value functions", "Distinguish state value and action value.", "Estimate both values for a fixed policy."),
        ("Bellman equations", "Relate immediate reward to future value.", "Perform a Bellman backup on the example MDP."),
        ("Monte Carlo methods", "Estimate a value from sampled episodes.", "Average returns from three complete episodes."),
        ("Temporal difference learning", "Explain a bootstrapped update.", "Compute a TD error and apply one update."),
        ("Q-learning and SARSA", "Distinguish on-policy and off-policy targets.", "Compare the two updates on the same transition."),
        ("Deep Q-networks", "Explain replay and target networks.", "Outline how a DQN trains from stored transitions."),
        ("Policy gradients", "Relate policy parameters to expected return.", "Sketch a policy update and identify one source of variance."),
    ],
    "Machine learning": [
        ("Prediction and targets", "Specify an input, target and baseline.", "Frame a prediction problem from a dataset."),
        ("Training and validation", "Separate fitting from evaluation.", "Choose a split that avoids leakage."),
        ("Loss and optimization", "Explain how a loss guides fitting.", "Calculate a loss for two predictions."),
        ("Model evaluation", "Choose a metric for the decision.", "Compare two models against the baseline.")],
    "Software architecture": [
        ("Requirements and constraints", "Identify measurable system requirements.", "Write two constraints for a project."),
        ("Component boundaries", "Separate responsibilities and interfaces.", "Draw a component diagram."),
        ("Data flow", "Trace a request through storage and services.", "Trace one failure and its recovery."),
        ("Architecture trade-offs", "Evaluate a design against its constraints.", "Record a decision and a rejected alternative.")],
}


def domain_for(goal):
    text = goal.casefold()
    return next((name for name in MAPS if name.casefold() in text), None) or (
        "Reinforcement learning" if re.search(r"\b(?:rl|q-learning|bellman)\b", text) else None)


def coverage(domain, records):
    result = []
    for title, objective, exercise in MAPS[domain]:
        aliases = [title, *re.split(r" and |, ", title)]
        refs = {}
        for r in records:
            if r.get("category") == "preference":
                continue
            if any(re.search(r"\b"+re.escape(alias.strip())+r"\b", r["excerpt"], re.I) for alias in aliases):
                refs.setdefault(r["id"], r)
        status = "Multiple saved references" if len(refs) >= 2 else "Limited documentation" if refs else "Not documented in sampled sources"
        result.append(dict(title=title, objective=objective, practice=exercise, coverage=status, resources=list(refs.values())[:3]))
    return result


def path(goal, records, personalized):
    domain = domain_for(goal)
    if not domain:
        return []
    steps = coverage(domain, records)
    preference = next((r for r in records if personalized and r.get("category") == "preference"
                       and re.search(r"example|practice|concise|detailed", r["excerpt"], re.I)), None)
    for index, step in enumerate(steps):
        previous = steps[index-1]["title"] if index else None
        step.update(reason=step["coverage"], prerequisite=previous, source=next(iter(step["resources"]), None),
                    checkpoint="Explain how this builds on "+previous+"." if previous else "Explain the starting concept in your own words.",
                    criteria="Complete the exercise and justify your reasoning.", done=False)
        if preference and not re.search(r"example|practice|concise|detailed", goal, re.I):
            step["reason"] += ". Study preference: "+preference["excerpt"][:160]
    return steps

