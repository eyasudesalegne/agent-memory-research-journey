"""All prompts used by the systems. Kept in one file so that the manuscript can quote them exactly."""

RELATION = """You compare a NEW memory entry with EARLIER memory entries.

For each EARLIER entry choose one label:
- UPDATE: the NEW entry gives a different value for the same specific fact (same subject and same attribute), so the earlier value is no longer current.
- SAME: the NEW entry restates the same value for the same fact.
- UNRELATED: anything else, including a different subject, a different attribute, or merely the same topic.

NEW entry (time {new_label}):
{new_text}

EARLIER entries:
{earlier}

Return JSON only: {{"relations": [{{"id": <id>, "label": "UPDATE|SAME|UNRELATED"}}]}}"""

CONSOLIDATE = """Write one short, self-contained statement of what is currently true according to the NEW entry.
Copy names, numbers and values exactly as they appear in the NEW entry. Do not mention the earlier value.
Do not add anything that is not in the NEW entry.

NEW entry (time {new_label}):
{new_text}

EARLIER entries that it replaces:
{earlier}

Return JSON only: {{"note": "<statement>"}}"""

RELATION_DIALOGUE = """You compare a NEW conversation excerpt with EARLIER memory entries from other conversations with the same user.

Consider only concrete facts about the user: what they own, how many, where they live or work, their status, plans, preferences, routines, records and counts.
For each EARLIER entry choose one label:
- UPDATE: the NEW excerpt gives a different, newer value for the same specific fact about the user, so the earlier value is no longer current.
- SAME: the NEW excerpt restates the same value for the same fact.
- UNRELATED: anything else, including the same topic without a changed fact.

NEW excerpt (time {new_label}):
{new_text}

EARLIER entries:
{earlier}

Return JSON only: {{"relations": [{{"id": <id>, "label": "UPDATE|SAME|UNRELATED"}}]}}"""

CONSOLIDATE_DIALOGUE = """The NEW conversation excerpt changes a fact about the user that EARLIER entries recorded.
Write one sentence stating the user's current fact, starting with "As of {new_label}, the user".
Use only information in the NEW excerpt and copy names, numbers and values exactly. Do not mention the earlier value.

NEW excerpt (time {new_label}):
{new_text}

EARLIER entries that it replaces:
{earlier}

Return JSON only: {{"note": "<sentence>"}}"""

MERGE = """Write one short, self-contained statement that summarises what these related memory entries say.
If they disagree, state what is true according to the most recent entry. Copy names, numbers and values exactly.

NEW entry (time {new_label}):
{new_text}

EARLIER related entries:
{earlier}

Return JSON only: {{"note": "<statement>"}}"""

VERIFY = """Compare a NOTE with its SOURCE text. Judge only whether the NOTE repeats what the SOURCE says.
Do not use your own knowledge of the world: the SOURCE may state things that are false in reality, and that does not matter.

SOURCE:
{source}

NOTE:
{note}

Does the SOURCE state every name, number and value that appears in the NOTE, with nothing changed and nothing added?
Return JSON only: {{"supported": true}} or {{"supported": false}}"""

EXTRACT = """Extract the distinct factual statements worth remembering from the text below: facts about the user, their preferences, plans and events, and any stated facts about the world.
Each statement must be self-contained: resolve pronouns and include names, dates and values when given. Copy names and values exactly.
If there is nothing worth remembering, return an empty list.

TEXT (time {label}):
{text}

Return JSON only: {{"facts": ["<statement>", ...]}}"""

UPDATE_OPS = """You maintain a memory of facts. For each NEW fact choose one operation relative to the EXISTING memory entries:
- ADD: the fact is new information.
- UPDATE: the fact changes or refines an existing entry. Give the id of that entry as "target" and the full replacement text as "text".
- DELETE: the fact shows that an existing entry is no longer true and gives no replacement. Give the id as "target".
- NOOP: the fact is already present.

EXISTING memory entries:
{existing}

NEW facts (time {label}):
{facts}

Return JSON only: {{"ops": [{{"fact": <index of new fact>, "op": "ADD|UPDATE|DELETE|NOOP", "target": <id or null>, "text": "<text for ADD or UPDATE>"}}]}}"""

ANSWER_SYSTEM_FC = (
    "You answer questions using only the memory entries provided. Entries are listed from oldest to newest and "
    "each has a time index. If entries conflict, the entry with the larger time index is correct. The memory may "
    "contradict real-world knowledge; always follow the memory.")

ANSWER_FC_SH = """Memory entries:
{memory}

Question: {question}
Reply with the short answer only."""

ANSWER_FC_MH = """Memory entries:
{memory}

Question: {question}
Reason step by step in at most three short sentences using the memory, then finish with a line of the form
Answer: <short answer>"""

ANSWER_SYSTEM_LME = (
    "You are an assistant with a memory of past conversations with the user. Memory entries are listed from oldest "
    "to newest with their dates. If entries conflict, the most recent one is correct. Answer the question using the "
    "memory. If the memory does not contain the needed information, say that you do not know.")

ANSWER_LME = """Memory entries:
{memory}

Current date: {date}
Question: {question}
Answer concisely."""
