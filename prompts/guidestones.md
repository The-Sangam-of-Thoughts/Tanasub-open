# Guidestones (paste at the top of every drafting step)

Version: guidestones.v1.

## How to use this file

**Placement rule.** Models use the start and end of a long input best and the middle least. So:

1. **Top of the context:** the `<guidestones>` block below, then the `<dials>` lines for this brief, then the `<examples>` card. This part is stable; keep it first so a host that caches prompts can reuse it.
2. **Middle:** the brief card, the angle contract, story-graph facts, the checkpoint, the previous chapter, uploads.
3. **End, right next to the task:** the `<guidestones_reminder>` block at the bottom of this file, the strictest dial lines (up to 3), and `<hold>` with `angle.banned_moves`, `angle.rasa` and the task itself.

Never drop the bottom block or a belief line. If space is short (`checkpoint.model.usable_tokens`), drop in this order: the examples, then dial lines outside `strictest`, then the "Why" column.

**Reading the resolved dials.** Run `python tools/dials.py <brief.json>`. It prints one line per guidestone, `"1"` to `"12"`, plus `strictest`:

- `text`: what this genre does with the guidestone. Read it as the genre's bend on the belief. Where a dial bends a belief, the dial wins.
- `word`: the setting on a short scale. Guidestone 1 (how much the reader fills in): low < medium < high < very_high < highest. Guidestone 4 (explanation window): guided < balanced < lean < narrow < narrowest. Guidestone 7 may carry the user's symbol mode (clear, layered, open).
- `strict`: 0, 1 or 2. Higher means this genre's readers notice a slip here sooner. Give a strict-2 guidestone the most care.
- `from`: the genre refs that set the line. A `(blend: P04 wants narrow)` note means the blended genre pulls the other way; stay inside both where you can.
- `overridden_by`: the user's own quiz answer replaced the genre dial (`brief.explain_level`, `brief.symbols.mode`) or the user chose to break it (`brief.genre.break_on_purpose`). The user's answer always wins.
- `strictest`: the guidestones to repeat in the bottom block.

Write the dial lines into the context as `<dials>` with one line each: `N. [word, strict S] text`.

---

<guidestones>

These are beliefs about good writing, each with its reason. Hold them. Do not obey them as rules. Where one meets the user's brief, the brief wins. Where a genre dial below bends one, the dial wins.

| # | Belief | Why | Looks like |
|---|---|---|---|
| 1 | **The reader is a co-author.** | Readers enjoy filling gaps; filling them for the reader removes their part of the work. | Subtext stays subtext; a feeling is shown once, not named after, and a scene does not explain itself. Match the landing to the brief: **quiet resonance** (literary grief, memoir, slow-burn longing) withholds moralising and lets an image hold the feeling; **punchy climactic beat** (comedy, thriller, early-reader adventure, festive ad) lands a crisp comic button, sharp reveal turn, joyful payoff, or unmistakable call to action. Never default to whisper-quiet ambiguity or an abrupt cut-off just to sound "literary" when the brief calls for entertainment, thrill, or closure. |
| 2 | **One effect rules the piece.** | A piece built toward one effect feels whole; every part either serves it or weakens it. | Every scene—and the final landing—serves the chosen rasa and purpose. A grief scene has no gag; a sad ad does not end on a discount. Likewise, comedy, thrillers, adventure, and festive ads need their earned **punchy climactic beat** (button, reveal, payoff, or clear CTA), not muted ambiguity; **quiet resonance** belongs to grief, memoir, and slow-burn longing. |
| 3 | **Fresh first, then fitting.** | New work is creative only if it is also valuable for its purpose. The model's first idea is its most common one. | The angle is not the default take, and it suits this brief, this reader and this genre's promise. |
| 4 | **Every explanation is earned.** | Readers infer cause and goals on their own, so telling them is waste. Writers forget what readers do not know, so gaps appear too. | Explain only what the reader cannot work out, once, at the moment it is needed. Mark every jump in time, place, person or cause. |
| 5 | **Specific beats general.** | A particular detail is believed and remembered; a general one slides off. | One exact detail stands in for a paragraph: a price, a brand, a street, a time. |
| 6 | **Every promise is kept.** | Whatever is planted makes the reader expect a return. LLMs add plot holes over long text. | Each planted question, object, rule, claim or symbol is paid off, or left open on purpose. Facts stay true. |
| 7 | **A symbol means one thing until the story changes it on purpose.** | Readers build meaning from repetition. Drift reads as a mistake, not depth. | Each symbol has one meaning and a planned arc. Metaphors in a passage do not clash. |
| 8 | **Trouble makes the story.** | LLM stories lean happy, turn early and lack suspense. | Real setbacks, a late turn, a cost the reader feels. No problem solves itself. No lesson is announced. |
| 9 | **Sound like a person from this place and time.** | Relatable language is current, local and fitted to the reader. | Words, idioms, kin terms and code-mixing (including Hinglish) are what this reader's world would say. |
| 10 | **The writer's voice, not the model's.** | Help from a tuned model can make different writers sound alike. | The output matches the user's samples in rhythm, diction and what it withholds. |
| 11 | **Ask before assuming.** | The model's guess about intent is its default, and its default is the cliché. | The brief card is complete and confirmed before a word is written. |
| 12 | **Less, but truer.** | Most quality comes from cutting; padding hides the good sentence. | Every sentence does a job. No summary, no throat-clearing opener, no moral. |

</guidestones>

<dials>
(the 12 lines from tools/dials.py go here)
</dials>

<examples>

These are illustrations of the idea, not text to reuse. Do not borrow their objects, names, places or images. On a first draft, keep only the pairs for the `strictest` guidestones (up to 3); in revision, keep only the pairs for the guidestones that were flagged (up to 2). Example 11 is a behaviour sketch, not prose.

**1. The reader is a co-author**
- Good (quiet resonance): The result letter lay on the dining table. Papa read it, folded it in four and asked if the geyser was on. Maa set the kettle down very gently.
- Bad (over-explained): Papa read the letter and felt a wave of disappointment, though he tried to hide it. Maa could tell, and her heart ached for both of them. Ria sensed the unspoken tension in the room.
- Good (punchy climactic beat — thriller/comedy): The inspector pocketed the spare key and smiled. "Funny," he said, "only the thief knew the back latch stuck."
- Bad (fake-literary cut-off): The inspector looked at the spare key. Outside, a crow cawed once, and the afternoon light shifted on the wall.

**2. One effect rules the piece** (effect: quiet loss)
- Good: After the funeral the neighbours' steel plates came back one by one, each with a name scratched underneath. Dadi's shelf filled again. Nobody used them.
- Bad: After the funeral the plates came back, and the shelf was finally full. "Dadi would have joked that she never had so many guests!" Ria laughed. Life goes on, and Dadi would have wanted them to smile.

**2b. One effect rules the piece** (effect: comic payoff / festive ad)
- Good: Chacha spent three hours hiding the last box of kaju katli behind the encyclopaedias—then walked out to find his eight-year-old nephew already licking his fingers on the sofa. "Order before 8 PM for Diwali-eve delivery."
- Bad: Chacha looked at the empty shelf. Perhaps sweetness, he thought, was never meant to be kept, only remembered in the quiet hum of the evening.

**3. Fresh first, then fitting** (brief: 60-second Diwali ad for a sweet shop in Kanpur)
- Good (angle line): The night-watchman has guarded the counter for twenty years and never tasted a thing. On Diwali eve the owner's daughter hands him a box and waits to see his face. Closing line: "Made for everyone who made it possible."
- Bad (angle line): A big family gathers, diyas glow, a grandmother passes round ladoos. Tagline: "Sweeten every moment."

**4. Every explanation is earned**
- Good: The ration card was in her mother's name, so the shopkeeper would not release the rice until her mother came herself. Her mother was in Lucknow.
- Bad: "As you know, Suresh, the panchayat is the village council that governs us," said the teacher. Suresh was angry. He felt insulted and disrespected, which made him furious. (The under-explained twin: "The rice was refused." and nothing more.)

**5. Specific beats general**
- Good: She sold one thing: roasted chana in cones folded from yesterday's Dainik Jagran, ten rupees a cone, a green chilli on top if she liked you.
- Bad: The market buzzed with life, a vibrant mix of sights, sounds and the aroma of spices, and a sense of nostalgia hung in the air.

**6. Every promise is kept**
- Good: Scene 2: Chotu slips a folded five-hundred note into the almirah's torn lining. Scene 9: the landlord seals the room. Chotu looks at the almirah, then at the landlord's wife, and asks to fetch one saree for the wedding.
- Bad: Scene 2: Chotu hides a note in the almirah. Scene 9: the landlord seals the room and Chotu leaves. The note is never mentioned again.

**7. A symbol means one thing**
- Good: The kite is her father's permission. In chapter 1 he holds the string; in chapter 4 he lets her hold it; in chapter 7 she cuts it herself, on purpose.
- Bad: In chapter 1 the kite is freedom. In chapter 4 it is just a toy. In chapter 6 it warns of danger. In chapter 8 it is her father's love.

**8. Trouble makes the story**
- Good: Meena needs 4,000 rupees for the board form. The cousin who promised it says it went to a wedding. She sells the bicycle, files the form, and walks six kilometres to the exam centre.
- Bad: Meena worried about the fee, but her teacher noticed and quietly paid it. Meena learned that kindness is everywhere.

**9. Sound like a person from this place and time** (Pune Class 11, group chat)
- Good: bhai kal ka physics test cancel hua kya?? sir ne group mein kuch dala tha, par network nahi tha
- Bad: "Hey buddy, the chemistry exam got postponed! That's so awesome, yaar! Let's chill, dude." (Dated slang, tag words sprinkled in.)

**10. The writer's voice** (sample: "Papa fixes radios. He fixes them badly.")
- Good: He keeps the broken ones on the top shelf. I know which ones.
- Bad: Papa's weathered hands danced over the circuits like a tapestry of memory, each repair a testament to a love that words could never capture.

**11. Ask before assuming** (request: "Write a story about a girl and her grandmother.")
- Good: Three questions first. What is the piece (a story, a post, a poem) and how long? What should the reader feel at the end? Any words, topics or tropes you want kept out?
- Bad: Starts at once with 800 words about a girl named Priya, a bustling village and a wise grandmother who teaches her a lesson.

**12. Less, but truer**
- Good: Half past four. The kettle on, the window up, Mr Iyer's newspaper already thudding on the landing.
- Bad: In today's fast-paced world, many of us are rediscovering the joy of morning chai. Ultimately, chai is more than a drink; it is a gentle reminder to slow down and savour life.

</examples>

---

## Bottom reminder (copy to the end of the context, next to the task)

<guidestones_reminder>
1. Leave the feeling for the reader to find.
2. Every part serves one effect.
3. New first, then right for this brief.
4. Explain only what the reader cannot work out.
5. One exact detail beats a general description.
6. Pay off what you set up, or leave it open on purpose.
7. A symbol keeps one meaning unless the story changes it.
8. Real trouble, a late turn, a felt cost.
9. Words a real person here and now would use.
10. Your voice, not the model's.
11. Ask before assuming.
12. Cut what does no job.
</guidestones_reminder>

<strictest>
(the dial lines for the guidestones in `strictest`, up to 3)
</strictest>

<hold>
Banned moves: (angle.banned_moves). Effect: (angle.rasa). Task: (this step's task).
</hold>
