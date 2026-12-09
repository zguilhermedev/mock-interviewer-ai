# Como explicar este projeto numa entrevista

Perguntas que um entrevistador de AI Engineer pode fazer sobre o projeto, com respostas curtas em inglês. Atualizado a cada fase.

**What does it do?**
It's a mock interview app. An AI interviewer runs an HR or technical interview in English, a separate pipeline analyses my English in each answer, and at the end I get a report on both the interview and my English. Every mistake becomes a spaced-repetition card.

**Why LangGraph instead of a simple loop?**
The interview is a state machine: plan, ask, wait for the candidate, decide between a follow-up and the next topic, close, evaluate. It has to pause for minutes while I answer and resume exactly where it stopped. LangGraph gives me that with `interrupt()` and a Postgres checkpointer, and each node is easy to test and trace.

**Why two separate tracks for the conversation and the analysis?**
Latency and neutrality. The interviewer has to answer in a few seconds and must not react to my mistakes, like a real interviewer. The English analysis runs in parallel on a cheaper model, stores structured results, and only feeds the final report.

**How do you keep costs under control?**
Every LLM, speech-to-text and text-to-speech call writes its cost to a usage table, using a price file. At 80% of a monthly cap the app switches the interviewer to a cheaper model and prefers local voice; at 100% it refuses new sessions but lets the current one finish. Prompt caching cuts the cost of the repeated interview history.

**Why a cascaded voice pipeline and not a speech-to-speech model?**
The tutor needs the literal transcript and word timings to evaluate English and fluency. A speech-to-speech model hides that. Cascading also lets me swap providers: Deepgram or Groq in the cloud, or whisper.cpp on my own GPU, behind one interface with automatic fallback.

**How do you know the evaluation is any good?**
(Fase 2) A golden set built from my own recorded answers, with errors labelled by hand. I track precision more than recall, because correcting correct English is the worst thing a tutor can do. Prompt or model changes only ship after they run against that set in LangSmith.

**What was hard?**
(Preencher depois de usar: por exemplo, o Whisper "limpando" hesitações, ou manter o checkpoint e o banco em sincronia.)
