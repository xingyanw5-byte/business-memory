# Design notes

A recurring report often needs one small piece of context. Which columns belong in it? What counts as a verified refund? An entire conversation is a poor substitute for a decision with explicit boundaries.

## Projects we studied

These are design references. Business Memory runs without these dependencies.

| Reference | Idea | How we use it |
| --- | --- | --- |
| [Hindsight](https://github.com/vectorize-io/hindsight/blob/1d492ff9f467c0a179c4176a1d5fe265499909cd/skills/hindsight-self-hosted/SKILL.md#L46-L95) | Separate memory banks and recall before a task. | Scope lookups to a project and decision. Never silently borrow another team's rule. |
| [Mem0](https://github.com/mem0ai/mem0/blob/01e71093f862b7a76d83384433f7be3a955da06e/mem0/memory/main.py#L920-L1030) | Consult existing memories during extraction and check for duplicates. | Let the host model reuse field names. Compare normalized conditions and outcomes locally. |
| [Graphiti](https://github.com/getzep/graphiti/blob/2019b9229f3a7a32ffe1d760da53235dc66ad4f4/graphiti_core/utils/maintenance/edge_operations.py#L776-L842) | Preserve the history of changing relationships. | Record replacements and retirements as events. Keep previous cases and reasons available. |
| [Self-Improving Agent](https://github.com/pskoett/self-improving-agent/blob/e958afb5bf697c7d22898f9bba53406e2e3261bd/self-improving-agent/SKILL.md#L30-L51) | Separate individual incidents from reusable lessons. | Save narrowly scoped corrections. Leave one-time exceptions in the current conversation. |

## What a rule change can break

Suppose a missing comment requires verification when the team has only two exports. A new proposal says every missing comment needs verification. What if the platform already confirmed that a particular comment was deleted? Replaying a counterexample exposes the change before anyone applies it.

The model interprets the request and selects evidence. The program checks exact string conditions. Two rules can overlap when all shared fields agree. If their outcomes differ the program blocks the proposed addition. This conservative check can flag real-world situations that need a more precise distinguishing field.

The preview token binds a proposal to the current history. SQLite checks it again inside a transaction, then reads the write back and replays cases. The token does not authenticate a user. Anyone with access to the files can modify the store.

## Limits and evaluation

This design favors a personal collection of high-value decisions. It reconstructs history by scope and checks saved cases against active rules. Large collections, shared access and complex business calendars would need additional design and testing.

Replay evaluates structured decisions. To measure model performance, compare direct prompting, manually supplied instructions and automatic recall on the same unseen messages. Track repeated mistakes, incorrect rule reuse, unsupported conclusions, processing time and context cost. No comparative performance claim is made here.
