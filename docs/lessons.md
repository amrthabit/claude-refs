# Lessons

What changed my mind while building this.

**Skills chosen by the model did not scale.** With a few dozen, the right one was often not opened, and there was no way to see that. Tying knowledge to folders removed the decision. Logging reads made the rest visible.

**Reminders do not make anyone read.** Several versions of "you must read X first" had little effect. Putting the core directly in context worked, and so did showing sizes, so that reading one section is an obviously cheap step.

**The cap hid the most important text.** One hook output had room for about 9500 characters, filled nearest folder first. In busy folders the general rules, coming last, were dropped. It took a look at the logs to notice, because nothing failed. Now they have an entry of their own, and what is left out is named.

**Always-loaded text only grows.** Each addition is reasonable and the sum is not. Mine reached about 150 KB per session before I measured it. It was cut to 85 KB with no rule lost, by moving the stories behind the rules elsewhere.

**Rules without reasons get misapplied.** With the reason attached, the model can tell when a rule does not fit.

**A rule nobody follows is not fixed by repeating it.** Length was my most frequent complaint, with a rule against it in place for months. Measure whether it was loaded, then shorten or automate.

**Stale is worse than missing.** Two contradicting notes cost more than none. Hence one home per fact, correction in the same turn, and diffs to running sessions.

**Automatic commits pay for themselves.** Nobody commits notes by hand. With one commit per edit, "what did this say on Tuesday" has an answer, and sending diffs to other sessions became possible.

**Make injected context visible.** Much odd behaviour turned out to come from hook text I had forgotten about.

**Guards on text have false alarms.** A guard that looks at command text will sometimes refuse something harmless. That is acceptable for a few precious folders and unbearable as a general approach.

**Handoffs beat compaction.** An automatic summary keeps the story and loses the exact command. A handoff written deliberately, with room to spare, keeps what the next session needs.
