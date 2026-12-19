# Building `gseq_x`: cover sheet

Thank you for doing this. You are building one SystemVerilog module from a written note. We want to know whether the note alone is enough for another person to build
hardware that behaves as it says, so **how you read the note matters as much as the result**. A mismatch is a useful finding, not a failure of yours.

**In this folder:** `SEQ_SPEC.md` (the note), `gseq_x.sv` (empty module with the ports), `cim_engine.sv` (the engine it drives), `tb_gseq_x.sv` (bench), `practice/`
(15 programs with expected outputs), `run.sh` (needs Verilator 5 or later).

**Rules**
1. Work from the note. Please do not look at, or ask for, the HopCIM repository, its sequencer, its results or its paper draft.
2. Put every question in writing in `questions.md`, also small ones. We answer in the same file. We will not show you our design.
3. If the note is unclear, ask, or write down what you assumed.
4. You may use an AI assistant, with these conditions: **not Claude, in any product** (Claude helped to write our own module, so the two would not be independent; check which model your editor uses);
   your own account and computer; keep the full conversations. If only Claude is available to you, tell us before you start. Other tools are free.
5. Hand over `gseq_x.sv`, the AI conversations, and half a page in your own words on how your module works, when the practice programs pass, at the latest on **19 February 2027**. We then run programs you have not seen. If outputs are wrong, we tell you which program and how many bytes.

**Section 6 of the note is the important part.** Please make your module follow it as you understand it. The bench does not check it, and we will not tell you our numbers before the end.

**Please fill in when you hand over**

| | |
|---|---|
| Name, date | |
| Had you seen HopCIM's sequencer, its cycle counts or its paper before? | |
| AI assistants used (product, model, version), and for what | |
| Hours spent, roughly | |
| What in the note was unclear, and what you assumed | |
| Signature | |
