# Memory for language-model agents when facts change: what I asked, what I tried, and what I learned

**Author:** Eyasu Desalegne Beyene

PhD Candidate, Department of Biomedical Engineering, Institute of Graduate Studies, Istanbul University-Cerrahpaşa, Istanbul, Türkiye

**Correspondence:** e.beyene@ogr.iuc.edu.tr

**Status:** working report, not peer reviewed. Version of 2026-12-14.

---

## Abstract

I wanted to know whether ideas from the neuroscience of memory could make an artificial agent better at keeping a record that stays correct while the world changes, and I wanted to test the answer on something that matters: the running record of a hospital patient. Over about two weeks I followed that question through seven rounds of experiments. Each round began with an assumption I believed and ended with evidence that changed my mind. The brain-inspired mechanisms did not help. A stricter design in which ordinary code keeps the record worked until the text became messy, and then failed without warning. A way for the memory to test itself was clever and did not pay for itself. The simplest design of all, reading the record again each time, turned out to be the best on my own test, and I then found that others had already published it. Finally, the one effect that survived on real hospital data disappeared when I replaced small models with strong ones. This paper tells that story in order, because the path taught me more than the destination. All code, every result and the dated notebook are public alongside it.

## 1. Where the question came from

I work in biomedical engineering, and I am drawn to the places where the study of the brain meets the building of intelligent systems. Language models can now act as agents: they carry out long tasks, use tools, and work for hours or days. What they cannot do is hold everything in view. An agent that works over a long period needs a memory, and most agent memories today are notebooks the model writes for itself. It summarises what it saw and reads its summaries later.

What caught my interest is what happens when a fact changes. In a hospital this happens constantly. A patient moves to another ward. A medicine is stopped. A dose is adjusted. A note written yesterday is now wrong, and so is every conclusion that was drawn from it. A human clinician handles this without much thought. An agent with a notebook does not.

The brain has an answer to this problem, or at least a set of mechanisms that look like one. New experiences are tagged when they are laid down. Later events can reach back and strengthen an earlier memory. During rest the brain replays experience and reorganises it. And when a memory is recalled it becomes briefly open to revision, a process called reconsolidation. My motive was simple: if these mechanisms let a brain keep its knowledge current, perhaps a version of them could do the same for an agent, and perhaps I could show it on a clinical task where being out of date has consequences.

I set myself two conditions. The experiments had to be real and tangible, not arguments. And the comparison had to be fair on cost, because a memory that is slightly more accurate and three times more expensive is not an advance. So I counted every word the model read or wrote, including the work a memory system spends maintaining itself.

I had one desktop computer with a single graphics card. That meant small, freely available language models for almost all of the work. This constraint shaped the whole story, and in the end it was the story.

## 2. First assumption: the memory should be selective

I began with what seemed the most natural idea. A brain does not store everything; it keeps what recurs and what fits. So I built a gate. Before the agent wrote anything into long-term memory, the gate asked whether the information had come up more than once and whether it contradicted what was already stored.

I tested it on two public benchmarks, one made of long conversations [7] and one built specifically around facts that are later overwritten [8, 9]. The gate changed nothing that mattered. On the conversation benchmark the gated agent answered 84 of 120 questions correctly and a plain agent with no gate answered 85. When I removed the "has this recurred?" part of the gate, accuracy on the second benchmark went up, not down.

I also learned something I had not been looking for. I had asked the model to check its own notes against their sources. It rejected nearly half of a set of notes that were word-for-word identical to the source. A model asked to verify is not a reliable verifier.

## 3. Second assumption: the brain's repair mechanisms will help

The gate was only the entrance to memory. The interesting part of the neuroscience is what happens afterwards, so I built the whole sequence: tagging entries that might later conflict, linking conclusions to the facts they came from, replaying and repairing during idle time, and re-checking a memory at the moment it is recalled. For the replay stage I borrowed a principle from the study of replay in animals: repair first what is most needed and where repair gains the most.

To test this I needed a task I fully controlled, so I wrote a generator of patient-record stories. Patients are admitted, medicines start and stop, wards change, and questions arrive that can only be answered correctly if the agent has kept up. I used real medicine names and the real laboratory tests that monitor them, taken from public drug labels and looked over by a physician colleague. Because the stories are generated, the correct answer to every question is known exactly.

Then I compared more than a dozen designs on equal cost: an agent with no memory that simply looks things up, an agent that keeps notes, agents that repair their notes eagerly or during idle time in various orders, and the full brain-inspired system.

Nothing separated them. On the smaller model every design landed in the same narrow band. On a larger model the best performer was the plainest one: no stored conclusions at all, just working the answer out from the original entries when the question arrived. The brain-inspired ordering of repairs was no better than repairing at random, and repairing the newest items first beat both.

When I looked for the reason, I found it in the notes themselves. About one note in three was already wrong at the moment the agent saved it. The agent was faithfully remembering its own mistakes. No amount of careful consolidation afterwards can fix a memory that was false when it was formed.

This was the first real turn in my thinking. I had assumed the problem was forgetting and staleness. The larger problem was that the model was a poor witness.

## 4. Third assumption: take the pen away from the model

If the model cannot be trusted to keep the record, I reasoned, then it should not keep it. In the next design the model's job shrank to reading one entry at a time and proposing what it said. Ordinary program code did everything else: it accepted a proposed fact only if the words actually appeared in the entry, it replaced old values with new ones, and it followed the chain of look-ups needed to answer a question.

The first results were the best I had seen: nearly every question answered correctly, on stories the system had never encountered, at lower cost than any earlier design. I was pleased, and I was suspicious, because the result had come after I adjusted the wording of my instructions on one story, and because the categories I had given the system matched the way my own generator built its stories. The test was easy for this design by construction.

So I made the test harder. I rewrote the stories in looser language, put several facts in one entry, and added sentences that looked like facts and were not. Accuracy fell by a fifth to a third. In one story more than half of one whole category of facts was stored wrongly, and the system gave no sign that anything was amiss. A different phrasing of the questions produced another silent failure: the model planned a chain of look-ups one step too long, and the code followed it with complete confidence to the wrong answer.

A record kept by code is tidy and cheap. It is also only as good as the single reading step that feeds it, and it does not know when that step has failed.

## 5. Fourth assumption: a memory can test itself

That silence bothered me more than the errors. A clinician who is unsure checks the chart. Could a memory know when it is unreliable?

I borrowed an idea from quality control in laboratories, where samples with known values are slipped in among the real ones. I planted invented patients, medicines and wards into the stories. The code knew the truth about every planted item, so by looking at how well the memory held those, it could estimate how well it held the real ones, and it could go back to the original entries whenever a category looked unreliable.

Before running anything I wrote down what would count as failure. The first version failed by that rule. It tracked the overall quality of a model well enough, but it completely missed the concentrated failures that mattered most. The reason was instructive: the damage to real facts came from other entries that mentioned a medicine or a ward in passing, and my planted items were never mentioned by anyone else. They lived a sheltered life.

I rebuilt the idea so that planted patients took planted medicines and lay in planted wards, exposed to the same interference as real ones. This time it passed both rules I had set in advance. It detected every badly failing category. And when the system acted on the signal, by re-reading the source for categories flagged as unreliable, accuracy rose noticeably for little extra cost.

I had also run a control, almost as an afterthought: a version that ignored the signal and simply re-read the source for every look-up. The control was the most accurate system of all. The memory was barely being used. The benefit I had attributed to self-testing was really the benefit of not trusting the memory in the first place.

## 6. Fifth assumption: then perhaps no memory is the answer

I followed the evidence and removed the store entirely. The model planned how to answer, code followed the plan, and at each step the model read the handful of original entries that mentioned the patient or medicine in question. Nothing was filed.

On my stories this was the clear winner: more accurate than every memory I had built, at lower cost, on all three models. On the smallest models it was more than twice as accurate as the code-kept store, which I now saw had been actively harmful there. I made a prediction in my notebook before trying stories three times longer, that a reader limited to the most recent entries would collapse and one without a limit would hold. Both halves came true. I then took the design to a public benchmark, fixed my settings on its smallest size, ran the larger sizes once, and it scored several times higher than a standard retrieval approach on the same model.

For a day I believed I had a finding. Then I searched the recent literature properly, and found that the same design had been published six months earlier [1], and that a stronger system already existed on the same benchmark [2].

This was the second turn, and it was about me and not about memory. Three times I had built first and searched afterwards. In a field moving this quickly, an idea that seems obvious after two weeks of work has usually seemed obvious to someone else a few months before.

## 7. Sixth assumption: real hospital data will tell a different story

One part of the work was still mine: the clinical setting. I turned to an openly available set of real, de-identified hospital records for one hundred patients [10], and built the record-keeping task from their actual ward transfers and medicine orders.

Real data corrected an assumption I had not known I was making. In my stories each patient had one medicine that needed monitoring. In the hospital, three admissions out of four had two or more at once, each with its own start, stop and dose changes. The question was no longer "what is this patient's monitored medicine?" It was "which medicines are active for this patient right now?", and the answer is a set that must be exactly right.

Real data also exposed a mistake of mine. My scoring treated a ward name and its abbreviation as different answers. I found this only by reading the wrong answers one by one, corrected it everywhere, kept the flawed results on file, and ran everything again.

The corrected results reversed what my stories had shown. Here the code-kept store was the accurate one, and re-reading was poor: the small models could not reconstruct the current set of medicines from a long list of orders, stops and discharges, and got roughly half of the questions right. The self-testing idea, tried once more on this data, failed the rule I had set for it. Its fallback was to re-read, and re-reading was worse than even a faulty store.

It looked as though I had finally found something solid and clinically meaningful: on real medicine timelines, reading is not enough.

## 8. The experiment I should have run first

Before building further on that, I did what I had been putting off. I took the plain re-reading approach, changed nothing, and ran it with five commercial models, from the most capable available down to two of the cheapest.

Every one of them read the record correctly. Three made no errors at all in two hundred questions. Two appeared to do badly, and when I read their replies I found the answers were right and only the formatting differed from what my scoring expected. I repeated all five runs ten days later and kept every raw reply; the picture was the same, with a single wrong answer from one model in the repeat.

The whole experiment cost less than five dollars across both runs. It showed that the difficulty I had been measuring for a week was not a property of clinical records or of reading. It was a property of small models. Others had also already published the general point that a record composed by code can beat reading the whole history [3, 4, 5], and one study reports near-perfect listing of active medicines by a large open model [6].

With that, there was no result left to build a paper of the usual kind on. There was, I think, a story worth telling.

## 9. What I take from this

About memory in agents, I now believe several things I did not believe at the start. An agent that saves its own conclusions is saving its own errors, and the errors are frequent. The brain's elegant rules for what to repair first gave me nothing, at least in the simple form I tried. Handing the bookkeeping to code makes a memory precise and brittle at once. A memory can be made to estimate its own reliability, but the estimate has to be earned under the same conditions as the real facts, and even then it may only tell you to do what you should have done anyway. And whether to store or to re-read is not a question with one answer: it flipped between my invented stories and real records, and then stopped mattering once the model was strong enough.

About doing research, the lessons are plainer and I will keep them longer.

Test the pessimistic claim on the strongest tool available before building on it. If my claim is that something fails, I should first try hard to make it succeed.

Search the literature before building, and again each time the idea changes shape.

Write down what would count as failure before looking at the result. Twice this stopped me from mistaking a pleasing correlation for success.

Always run the control that ignores the clever part. Mine showed that the clever part was not what helped.

Read the wrong answers by hand. Every flaw in my own scoring was found that way and none by looking at summary figures.

Distrust a result that arrives just after adjusting something on the same example. Make the test harder before believing it.

And a personal one. I started with a mechanism I found beautiful and went looking for a problem it could solve. I would now start from the other end.

## 10. Limits of this work

I want to be exact about what this record can and cannot support.

The stories I generated were development material throughout; I never froze the design and tested it on a fresh, untouched set. Most comparisons rest on three stories and a single run each, so small differences mean little. The local models were small, which the final experiment shows to be decisive. That final experiment used one stretch of hospital record and tested only the re-reading approach with strong models; I did not run the code-kept store with them, nor try longer records.

The hospital entries were written from templates, because the open data set contains no free-text notes; real clinical writing is harder. The physician's check of the medicine and test pairs was given verbally and is not documented. Nothing here is a claim about patient safety or clinical benefit; it is a simulation of record keeping.

To free disk space I deleted the saved replies of the local models before deciding to publish. Their results remain, question by question, but those runs cannot be replayed from the original outputs. The commercial-model runs were repeated afterwards and their raw replies are included.

I confirmed that each paper I cite exists under the identifier given. What I say about their findings is as their authors report it and I did not re-derive it.

## 11. Where everything is

The repository that accompanies this paper (https://github.com/eyasudesalegne/agent-memory-research-journey) contains the code and its tests, one result file for every run, the raw replies of the commercial-model runs, and the dated notebook in which each step, error and change of direction was written down as it happened. A separate file, `experiment_catalogue.md`, lists every experiment with its numbers for readers who want them. No data set is redistributed; the README gives the sources and licences.

## 12. Tools

I planned and directed this study and decided each change of direction. I used an agentic AI coding assistant as a tool to help write and run the code, search the literature and draft text. I reviewed its output and I am responsible for everything reported here.

## References

1. Reddy V. et al. Reliable Post-Retrieval Assembly for Agent Memory: Separating Evidence Extraction from Policy Execution. arXiv:2606.01435, 2026.
2. Song Z. et al. Contract Memory Compiler: Resolve, Then Traverse. arXiv:2609.32658, 2026.
3. Lee J. Learning to Read Events for Exact State Tracking with Frozen Language Models. arXiv:2611.25211, 2026.
4. Fan X. et al. Can Agent Memory Systems Track Evolving State? arXiv:2608.19652, 2026.
5. Deng H. et al. Stale, Misattributed, or Late: Where Personal Memory Fails Before Generation. arXiv:2610.10265, 2026.
6. Pator S. Serialisation Strategy Matters: How FHIR Data Format Affects LLM Medication Reconciliation. arXiv:2604.21076, 2026.
7. Wu D. et al. LongMemEval: Benchmarking Chat Assistants on Long-Term Interactive Memory. arXiv:2410.10813.
8. Hu Y. et al. Evaluating Memory in LLM Agents via Incremental Multi-Turn Interactions (MemoryAgentBench). arXiv:2507.05257.
9. Zhong Z. et al. MQuAKE: Assessing Knowledge Editing in Language Models via Multi-Hop Questions. arXiv:2305.14795.
10. Johnson A. et al. MIMIC-IV Clinical Database Demo, version 2.2. PhysioNet, 2023.
