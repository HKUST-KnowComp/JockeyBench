# Prompts and tool schemas

The text the paper's agents read (Appendix C). `tests/test_prompts.py` checks that the code still renders it.

* `code-as-policy/`: system prompt, tools, session tasks and an example first message, in the 0.6.0 wording of the paper's runs.
  The package now sends 0.6.1; [`revisions.py`](../src/jockeybench/protocol/revisions.py) lists the differences.
* `llm-as-policy/`: system prompts of the warmup, the daily update, the race forecast and its repair, their tools, and templates of
  the messages. Values in angle brackets are filled in at run time.
