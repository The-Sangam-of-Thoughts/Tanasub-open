# Intake quiz (P1): run-time steps for the host

Write nothing until the user confirms the card.

## Rules

- **Always use the host harness's native interactive quiz / multiple-choice pop-up tool** (e.g., `ask_question`, `AskUserQuestion`, or equivalent interactive question UI) for every quiz round and the brief confirmation screen. Fall back to plain-text numbered questions **only** when the harness has no interactive pop-up tool available.
- **Keep craft jargon and internal keys hidden from the user.** Never show field paths, enum codes, or writing-craft terms (like `rasa`, `POV`, `explain_level`, `lean`, `code_mix`, `GenreRef`, or `CheckKey`) in questions, options, or the summary card. Always ask using the everyday English wording below, and silently map the user's pick to the JSON key and value shown after `→` or `(store ...)`.
- Ask about the writing, never the writer (no name, age, school, contact, identity).
- No safety layer: no religion, caste, community or minors' checks, no "community reader".
- At most 5 questions a round, one reply each; show "round N of M". At most 8 options a list, in fixed order, plus "Something else (write it)" and "You decide".
- Use this wording. Map free text to fields in the user's words; if it fits no allowed value, ask "Did I get that right?". Never add, soften or judge.
- When presenting options, include the plain-English explanation of what each choice does to the piece so a beginner with no background in writing craft knows what they are picking.

## Rounds

**A. What**
- A1 What are you writing?
  - `story` (a complete standalone story)
  - `chapter` (one part or episode of a longer work)
  - `poem or song` (a poem, song lyrics, or spoken-word piece)
  - `script (film, web, stage, ad)` (dialogue and stage or camera directions written to be performed)
  - `ad or tagline` (short promotional writing or a single memorable slogan)
  - `social post` (short post for Instagram, LinkedIn, X, etc.)
  - `essay or non-fiction` (an opinion piece, explainer, article, or true-subject writing)
  - **`memoir, personal essay or life story`** (true writing drawn from your own life)
  - `speech` (something written to be spoken aloud to an audience)
  → `form`
- A2 How long, and where will it appear?
  - Unit: `words` (for stories, essays, or articles), `seconds` (for audio, video, or ads), or `lines` (for poems or songs), plus a target number.
  - Where readers or viewers will see it: `book or magazine` (print or long-form reading), `print ad` (poster, newspaper, or flyer), `Instagram or short video` (fast-scroll social feed), `website or blog` (online article or page), `stage or live` (performed in person), `screen (OTT or film)` (streaming or cinema), `school or college` (campus publication, assignment, or event), `other`.
  → `length`, `venue`
- A3 New, or continuing earlier work?
  - `new` (starting fresh with no earlier parts)
  - `a saved project` (continuing a draft or project you already started)
  - `a series` (a new episode or part of an ongoing series — ask: "What must stay the same?")
  → `continuation_of`, `context.facts`

**B. Genre and blend**
- B1 Which genre fits best? Any blend?
  - `literary and magical realism` (everyday character-focused stories, or ordinary life with one impossible touch — map to `P01`)
  - `mystery and crime` (a puzzle, investigation, or crime to solve — map to `P02`)
  - `thriller` (fast suspense, danger, and a race against time — map to `P03`)
  - `horror` (fear, dread, or creepy tension — map to `P04`)
  - `science fiction` (future tech, space, or a big "what if" science idea — map to `P05`)
  - `fantasy` (magic, imagined worlds, or myth — map to `P06`)
  - `romance` (love, attraction, and the obstacles between two people — map to `P07`)
  - `historical and adventure` (set in the past, or driven by a journey or quest — map to `P08`)
  - `young readers` (written for children or teens — map to `P09`)
  - `comedy and satire` (meant to make people laugh or poke fun at something — map to `P10`)
  - `Indian forms and retellings` (epics, folklore, regional or traditional Indian storytelling — map to `P11`)
  - `poetry and song` (poems, lyrics, or rhythm-led writing — map to `P12`)
  - `drama and screen` (stage plays, screenplays, or interactive scripts — map to `P13`)
  - `non-fiction` (true facts, ideas, reporting, or personal life — map to `P14`)
  - `marketing` (ads, brand messages, or campaigns meant to persuade — map to `P15`)
  Then ask the subgenre using plain names from `python tools/run.py subgenres <Pxx>`. → `genre.primary`, `genre.blend` (stored as `GenreRef` codes like `"P07/1.1"`). If "You decide": propose a subgenre; store its code when the user agrees.
- B2 Which expectations of this genre do you want to keep (stick to what readers love about it), and which to break on purpose (twist or break the usual pattern)? Show `python tools/brief.py checklist <GenreRef>` items in two plain-English columns ("must-haves" vs. "clichés to avoid or twist"), showing the text rather than raw codes. Store the picked **keys** (e.g. `"P07/1.1#M3"`) in `genre.keep` / `genre.break_on_purpose`; store free text only if the user writes their own.

**B-genre (BG1 to BG5).** Ask the primary genre's core questions in order, skipping any already answered (ending is F3, series is A3); if there is a blend, give it the last one or two slots. Store as `genre_answers: {q: "Pxx/Qn", label, answer}`. Ask each in plain English:

| Pkg | Core questions, in order |
|---|---|
| P01 | Q5 how much is true and which parts are lived (if any part is lived, also ask the Memoir question below); Q2 the one impossible thing and who treats it as normal (e.g., a clock that runs backwards, and whether neighbours shrug or panic); Q4 what kind of narrator tells it and what they hold back; Q8 how plain and simple vs. rich and poetic the language should be; Q6 whether any non-English words stay untranslated |
| P02 | Q2 clue fairness (should the reader see every real clue on the page in time to solve it before the reveal — e.g., spotting the muddy shoeprint in chapter 2?); Q3 whether the reader tries to guess who did it, or already knows and watches the detective catch them; Q4 the detective's biggest strength and flaw; Q9 real-world police and legal steps vs. dramatic, movie-style action; intensity (ask the Intensity question below) |
| P03 | Q2 whether the reader knows who the villain is; Q4 the deadline or countdown, and what goes wrong if time runs out; Q5 what the hero stands to lose; Q6 what the villain actually wants; Q8 real-world rules and institutions vs. dramatic, movie-style action |
| P04 | Q2 how much of the threat the reader sees; Q4 where the threat comes from (ghosts/supernatural, human, or unknown); Q7 whether humour or dark comedy sits alongside the scare; Q8 why the main character refuses to believe it at first; intensity (ask the Intensity question below) |
| P05 | Q1 the one big "what if" science or tech change in one sentence (e.g., "everyone's dreams are recorded by the city"); Q2 how realistic the science should feel (strict real-world physics vs. loose movie-style sci-fi that skips the technical math); Q4 three limits of the tech/world and what using it costs; Q7 whether it's a warning, a thought experiment, or an adventure; Q10 tired sci-fi clichés to avoid (save to the "hate" list in F5) |
| P06 | Q2 where the world comes from (invented, historical, or myth-based); Q3 magic rules (strict rules with a cost vs. mysterious/unexplained); Q4 what's at stake; Q5 if using a real myth, is it a faithful retelling or just inspiration; Q6 any fixed names, map details, or prophecy |
| P07 | Q2 what each lead wants, fears, and how they talk; Q3 what keeps them apart; Q4 whose eyes we see the story through and how their voices differ; Q6 romance and intimacy level (keep it sweet with glances and hand-holding, fade out at the bedroom door, or show intimate scenes directly — e.g., a forehead kiss vs. a closed door vs. an explicit scene) and whether clear consent is shown on the page; Q7 whether family gets involved directly in the story |
| P08 | Q2 place, time period, and languages spoken; Q3 any real historical figures and how much can be invented; Q5 how strict the historical accuracy should be; Q6 how the hero clashes with the rules or expectations of that time; Q7 if it rewrites history ("what if things happened differently?"), the one big change from real history |
| P09 | Q1 reader age band and who actually buys it (parent, school, or kid); Q2 how simple the language and reading level should be; Q4 what the child lead wants right now; Q5 what adults are not allowed to do for the child; Q6 format (picture book, read-aloud, or rhyme) |
| P10 | **First: "Coach your own jokes first, or write jokes now?"**; Q1 kind of laughter (e.g., clever puns, everyday relatable situations, over-the-top silliness, or dark humour); Q2 who or what is the target; Q3 how gentle vs. biting/edgy the jokes should be; Q8 meant to be read silently on a page, or performed aloud on stage/video |
| P11 | Q2 which epic or tradition and which telling/version; Q3 whose eyes we see it through and what that telling leaves out; Q5 language, everyday vs. grand/formal tone (e.g., casual street speech vs. classic epic voice), and whether unfamiliar local or classical words are explained in place or left untranslated; Q7 which generations and region; Q8 small-town or local feel (if set in a specific town or neighbourhood) |
| P12 | Q1 form (e.g., unrhymed free verse, rhyming song lyrics, ghazal, or sonnet); Q3 meant to be read silently, spoken aloud, or sung (and length); Q4 tune, beat/rhythm pattern, or syllable count; Q7 one real, specific detail the reader can see, hear, or smell; Q8 what to hint at rather than say outright |
| P13 | Q1 form (stage play, short film, web series, audio drama, etc.); Q3 script format and language; Q4 length and any hard time/page limit; Q5 the main character's hidden wish they don't say aloud; Q7 whether the viewer or reader gets to make choices that change the story |
| P14 | Q3 what real material or sources you have and what stays blank (ask the Memoir question if it draws on your life); Q4 whether all facts are checked and verified true; Q5 the main question the piece tries to answer; Q6 for an opinion piece: main point, biggest counter-argument, and why it matters now; Q1 kind of non-fiction (if not already clear — e.g., explainer, interview, opinion piece, report) |
| P15 | Q3 the one main promise (e.g., "delivers in 10 minutes") and the one action you want (e.g., "sign up today"); Q8 brand or campaign guidelines to follow (if any); Q10 if creator/influencer content: paid, gifted, or unpaid/organic, and whether a disclosure tag like "#ad" is needed; Q12 if AI-made, should it say so?; Q9 festival tie-in (facts only) |

**Intensity:** "How directly should intense or sensitive moments be shown on the page — none (left out completely), hinted at (suggested off-page, e.g., a door closes or someone flinches), or shown directly (explicit on the page)? Ask only for what fits this piece: violence/gore, romance/physical intimacy (e.g., a kiss vs. an explicit scene), or swearing/coarse language (e.g., none, mild words like 'damn', or raw street swearing / gaali)." A dial, not a safety setting.

**C. Intent and purpose**
- C1 What main feeling should the reader be left with at the end? (Ask in everyday words — never show the term `rasa` to the user):
  - `love` (warmth, romance, longing, or deep affection)
  - `laughter` (amusement, joy, or comic relief)
  - `sorrow` (grief, empathy, or bittersweet ache)
  - `anger` (outrage, fire, or righteous fury)
  - `courage` (pride, determination, or heroic energy)
  - `fear` (dread, tension, or fright)
  - `disgust` (revulsion, shock, or recoil)
  - `wonder` (awe, curiosity, or amazement)
  - `calm` (peace, stillness, or acceptance)
  Then ask: "In your own words, what exact feeling should linger?" → `effect.rasa` (main pick), `effect.supporting` (any secondary picks), `effect.reader_feels` (the user's own words).
- C2 What should they think or do afterwards? For an ad: the one action you want them to take (and put the one main promise in E2). → `purpose.think_or_do`
- C3 How will you know it worked? (e.g., they share it, finish it in one sitting, click the link, or feel seen) → `purpose.success_test`

**D. Audience** (the reader)
- D1 Who reads it? Age band (`under 8`, `8 to 12`, `13 to 17`, `18 to 25`, `26 to 40`, `41 to 60`, `over 60`, `mixed`), background (e.g., students, parents, engineers), city or region. → `audience.age_band`, `.background`, `.region`
- D2 Which language, and how formal?
  - Language: `English`, `Hindi`, `Hinglish`, or another.
  - Tone/formality: `casual` (everyday chatty, e.g., talking to a friend — store `"low"`), `medium` (clear and natural — store `"mid"`), `formal` (polished or official — store `"high"`).
  - Writing script: `English alphabet (ABC)` (store `"latin"`), `Hindi / Devanagari script (अआइ)` (store `"devanagari"`), or `both` (store `"both"`).
  - Blending languages (for example, slipping Hindi words into English): `pure single language` (stick to one language only — store `"none"`), `a few borrowed words` (mostly one language with occasional familiar words, e.g., "chai", "yaar" — store `"light"`), `natural everyday mix` (switches freely between languages the way people actually talk — store `"native"`).
  → `audience.language` (`"en"`, `"hi"`, `"hinglish"` or the user's word), `audience.formality`, `audience.script`, `audience.code_mix`
- D3 What do they already know about this subject, brand or story?
  - `never heard of it` (no background at all — store `"unaware"`)
  - `know the problem` (they feel the issue, don't know fixes exist — store `"problem"`)
  - `know solutions exist` (they know options exist, not yours — store `"solution"`)
  - `already know you` (they are already familiar with this brand or story — store `"product"`)
  - `already want it` (ready to act or buy — store `"most"`)
  → `audience.awareness` (`unaware`, `problem`, `solution`, `product`, `most`)

**E. Background and context**
- E1 What facts about the world, characters, product or brand must the piece stay true to? Are any real people, brands or institutions in it? → `context.facts`, `.uploads`. Real names: add one card line ending "⚖️ Verify with CA/lawyer"; ask nothing more.
- E2 What must appear (specific facts, moments, promises, or lines that cannot be left out)? → `context.must_include`
- E3 Do you have earlier episodes, style guides, or reference files to attach? → `context.uploads`; if retelling a known myth or classic, note which version/telling → `context.telling_note`.

**F-a. How it is told**
- F1 Who tells the story, and when does it happen? (Never show the label `POV` to the user):
  - Who tells it:
    - `I` (inside one character's head, e.g., "I opened the door" — store `"first person"`)
    - `you` (speaks directly to the reader, e.g., "You hear the train arrive" — store `"second person"`)
    - `he or she` (follows one character closely from outside, e.g., "Riya watched the clock" — store `"close third"`)
    - `outside narrator` (an all-seeing storyteller who can look inside anyone's mind — store `"outside narrator"`)
  - When it happens:
    - `past` (already happened, e.g., "she ran")
    - `present` (happening right now, e.g., "she runs")
    - `future` (will happen, e.g., "she will run")
    - `mixed` (shifts between times; for a poem or song, ask "whose voice is speaking?")
  → `pov`, `tense`
- F2 How much should I explain? (Ask using the plain options below — never show the internal value `"lean"` to the user):
  - `show, don't explain` (trust the reader to connect the dots from action and clues — store `"lean"`)
  - `balanced` (clear enough to follow easily, while still leaving room to guess between the lines — store `"balanced"`)
  - `spell things out` (explain connections, motives, and background clearly so nothing is missed — store `"guided"`)
  → `explain_level`
- F3 How should it end?
  - `closed` (all main threads are tied up)
  - `open` (leaves room for the reader to wonder)
  - `twist` (a final surprise turn that changes how you see what came before)
  - `call to action` (asks the reader to do something next, e.g., "sign up" or "share" — store `"call_to_action"`)
  Genre-specific labels (for example, in romance: wedding, promise, or "for now") map to one of these; save the genre label in `genre_answers` and the mapped value here. → `ending`
- F4 How fast should it move? (For a poem or song, ask "tempo" or "speed"):
  - `slow burn` (takes its time building mood and detail — store `"slow"`)
  - `steady` (even, natural forward movement — store `"steady"`)
  - `fast` (quick, punchy, with little pause — store `"fast"`)
  → `pace` (`slow`, `steady`, `fast`)

**F-b. Voice and symbols**
- F5 Paste writing you love and writing you hate (yours or others'). Which writers, films or voices do you want to sound like or stay away from? → `voice_samples` (never copied to `user_boundaries`)
- F6 Hidden meanings or symbols: should any recurring object, image, or idea be `clear` (obvious on first read), `layered` (works on the surface and hints at a deeper meaning), or `open` (left for the reader to interpret)? Any symbol you already have in mind, and what does it mean to you? → `symbols`

**G. Boundaries**
- GB1 "Anything you want kept out of this piece — words, story clichés, or topics? This is your list only; I add nothing. Write 'none' if there is nothing." → `user_boundaries`, verbatim. "none" is `[]`, not "you decide".
- GB2 (ads, or factual claims) "Which claims may the piece make, and what proves each? Paste your facts sheet. Anything outside it will be marked unverified." → `claims_allowed`

**H. Starting idea**
- H1 Do you already have a main idea, opening hook, or image in mind? → `angle_seed`

## The memoir question

Ask it (one BG slot) when A1 is the memoir choice, `genre.primary` is P14/1.2 or P01/1.4, P01's mode answer is "autofiction" (fiction loosely based on your own life), typed A1 reads as the user's life, or the user says yes to "Does this draw on real events from your own life?" (ask when unsure; unsure is never no).

> Some of this is from your life. Which of these may I do? Pick only what you allow.
> 1. Nothing. Use only what you tell me; leave a gap and ask.
> 2. Invent small details (a colour, a street, a smell) to bring a real scene to life.
> 3. Change names or merge people (combine two real people into one character for privacy or flow).
> 4. Reorder or compress events (shift the timeline or combine days so the story flows).
> 5. Invent a memory or a conversation (write dialogue or a moment that wasn't recorded).
> 6. Exaggerate for effect (heighten a reaction or detail for comedy or drama).
> Anything you want to hold back: ____

- Not asked, option 1, or none: `invent_personal_detail: false`, `parts_allowed: []`. Any of 2 to 6: true; `parts_allowed` = the kinds of invention picked, not parts of the piece; the user's words in `permissions.recorded_words`.
- **Never "you decide":** keep false and say "I'll invent nothing about your life unless you say so."
- Detection and uploads never grant it. Never pre-tick.

## "You decide" and skip rules

- Every question offers "You decide" except A1 and the memoir question: add the path to `answered_by_user`, scalar `null`, list `[]`, `field_source[path] = "you_decide"`.
- Only the user chooses it; a blank gets one re-ask, then blocks confirm. Offer "You decide for the rest of this round", never "skip the rest".
- Short piece (tagline, post, a few-line poem): F6 is `clear`, `[]`, `field_source = "rule_default"`.
- **Continuing:** one "Still true?" screen in plain English for genre, audience, narrator/time, voice samples, explanation level, symbols, boundaries, allowed claims, and world facts (if Yes, store `checkpoint_confirmed` in `field_source` for `genre`, `audience`, `pov`, `tense`, `voice_samples`, `explain_level`, `symbols`, `user_boundaries`, `claims_allowed`, `context.facts`). Re-ask form, length, venue, purpose, feeling, ending, pace, starting idea, and must-include items suggesting the old answer. **Always re-show permissions:** "Last time you said I may invent: … Still true?"

## The brief card

Fill the template (`python tools/brief.py new` prints it), run `python tools/brief.py validate brief.json`, fix every error. Show it on one screen in plain English (memoir answer right after the form; samples cut to 120 characters; never show raw JSON keys or codes like `rasa` or `lean`), ending **[Looks right] [Change something]**.

"Looks right" sets `confirmed: true`. "Change" re-asks that line only, then `version + 1`, `confirmed: false`. No confirm while anything is unanswered.

```json
{
  "id": "brf_", "version": 1, "confirmed": false, "project_id": "",
  "form": "",
  "length": {"unit": "words", "target_words": null, "target_seconds": null, "target_lines": null},
  "venue": null, "continuation_of": null,
  "genre": {"primary": null, "blend": [], "keep": [], "break_on_purpose": []},
  "genre_answers": [],
  "effect": {"rasa": null, "supporting": [], "reader_feels": null},
  "purpose": {"think_or_do": null, "success_test": null},
  "audience": {"age_band": null, "background": null, "region": null, "language": null,
               "formality": null, "awareness": null, "script": null, "code_mix": null},
  "context": {"facts": [], "must_include": [], "uploads": [], "telling_note": null},
  "pov": null, "tense": null,
  "voice_samples": {"love": [], "hate": []},
  "explain_level": null, "ending": null,
  "symbols": {"mode": null, "intended": []},
  "pace": null, "user_boundaries": [], "claims_allowed": [], "angle_seed": null,
  "permissions": {"invent_personal_detail": false, "parts_allowed": [], "recorded_words": null},
  "answered_by_user": [], "field_source": {}
}
```
