# A possible duplicate

What a skill does when a `Brain_tell` answer carries `possible_duplicates`. The brain has
already written the card it was told; it names cards the new one may duplicate. An answer
without the field changes nothing. Nothing is merged without the person's answer.

`<plugin root>` below is the absolute plugin root your skill's SKILL.md shows in its own
`_tell_report.py` commands; put it in place of the placeholder before you run one.

## Read what the brain named

Hand the field to the helper as the answer returned it; never read it by hand:

```bash
python3 "<plugin root>"/scripts/_tell_report.py duplicates <<'FM_ANSWER_END'
{"possible_duplicates": <the field, as returned>}
FM_ANSWER_END
```

It prints a JSON list, one entry per candidate you may act on: `node_id`, `title`, `state`,
`follow_up`, and the `question` and `options` to ask. An empty list ends here.

A report that already named a card in `replaces` or `same_as` takes no follow-up, since a
report names one card only: tell the person each candidate's title, state and node id, and
ask nothing.

## Ask

**Stop before the next call.** For each candidate, ask the person its `question` through
`AskUserQuestion`, word for word, offering its two `options` by their labels, word for word,
and nothing else. A typed answer is no choice: ask again with the same options. Never answer
for the person.

## Send what the person chose

| The person chose | Send |
|---|---|
| `same` | the report `follow-up` prints |
| `different` | nothing; say the card stays as told |

```bash
python3 "<plugin root>"/scripts/_tell_report.py follow-up <<'FM_FOLLOW_UP_END'
{"report": <the report exactly as you sent it>, "candidate": <the candidate as printed>}
FM_FOLLOW_UP_END
```

Send the printed report as the next `Brain_tell` call, unchanged. Build it from the report
exactly as you sent it: the follow-up reaches the card just told only when its content is the
same, and a report that differs is answered `conflict`.

The follow-up names the candidate in `same_as`, which links the card just told to it;
nothing is written on the candidate. Outside a decision it says `decided_by: human`: the person said it. In a decision
report `decided_by` keeps the value it had, since there it says who took the decision; for a
decision an agent took, the brain files the `same_as` as a proposal a person accepts. This
`same_as` is the person's answer, not a confirmation of anything.

## Report the answer

The follow-up answers `duplicate`: it landed on the card just told, and that is the expected
answer, not "nothing happened". Report its `state` as given, and a refusal as the skill
reports any other. A follow-up answer that names possible duplicates again is not asked about
again.
