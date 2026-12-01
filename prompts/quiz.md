# Intake quiz (P1): run-time steps for the host

Write nothing until the user confirms the card.

## Rules

- **Always use the host harness's native interactive quiz / multiple-choice pop-up tool** (e.g., `ask_question`, `AskUserQuestion`, or equivalent interactive question UI) for every quiz round and the brief confirmation screen. Fall back to plain-text numbered questions **only** when the harness has no interactive pop-up tool available.
- Ask about the writing, never the writer (name, age, school, contact, identity).
- No safety layer: no religion, caste, community or minors' checks, no "community reader".
- At most 5 questions a round, one reply each; show "round N of M". At most 8 options a list, in fixed order, plus "Something else (write it)" and "You decide".
- Use this wording. Map free text to fields in the user's words; if it fits no allowed value, ask "Did I get that right?". Never add, soften or judge.
- When presenting options, include the plain-English explanation of what each choice does to the piece so a beginner with no background in writing craft knows what they are picking.

## Rounds

**A. What**
- A1 What are you writing?
  - `story` (a complete standalone narrative)
  - `chapter` (one part or episode of a longer work)
  - `poem or song` (verse, lyrics, or spoken-word piece)
  - `script (film, web, stage, ad)` (dialogue and action formatted for performance or screen)
  - `ad or tagline` (short promotional copy or a single memorable line)
  - `social post` (short-form post for social media)
  - `essay or non-fiction` (an argument, explainer, opinion piece, or true-subject article)
  - **`memoir, personal essay or life story`** (true writing drawn from your own life)
  - `speech` (something written to be spoken aloud to an audience)
  → `form`
- A2 How long, and where will it appear?
  - Unit: `words` (for prose/articles), `seconds` (for audio/video/ads), or `lines` (for poetry/songs), plus a target number.
  - Venue (where readers or viewers will see it): `book or magazine` (print or long-form reading), `print ad` (poster, newspaper, or flyer), `Instagram or short video` (fast-scroll social feed), `website or blog` (online article or page), `stage or live` (performed in person), `screen (OTT or film)` (streaming or cinema), `school or college` (campus publication, assignment, or event), `other`.
  → `length`, `venue`
- A3 New, or continuing earlier work?
  - `new` (starting fresh with no prior instalment)
  - `a saved project` (continuing a draft or project you already started)
  - `a series` (a new episode or part of an ongoing series — ask: "What must stay the same?")
  → `continuation_of`, `context.facts`

**B. Genre and blend**
- B1 Which genre fits best? Any blend?
  - `literary and magical realism` (P01 — character-driven stories, or everyday life with a touch of the impossible)
  - `mystery and crime` (P02 — a puzzle, investigation, or crime to solve)
  - `thriller` (P03 — high-stakes suspense, danger, and a ticking clock)
  - `horror` (P04 — fear, dread, or the unsettling)
  - `science fiction` (P05 — future tech, space, or a "what if" scientific change)
  - `fantasy` (P06 — magic, imagined worlds, or myth)
  - `romance` (P07 — love, attraction, and relationship obstacles)
  - `historical and adventure` (P08 — set in the past, or driven by a journey/quest)
  - `young readers` (P09 — written for children or teens)
  - `comedy and satire` (P10 — meant to make people laugh or poke fun at something)
  - `Indian forms and retellings` (P11 — epics, folklore, regional or traditional Indian storytelling)
  - `poetry and song` (P12 — verse, lyrics, or rhythm-led writing)
  - `drama and screen` (P13 — plays, screenplays, or interactive scripts)
  - `non-fiction` (P14 — true facts, ideas, reporting, or personal life)
  - `marketing` (P15 — ads, brand copy, or campaigns meant to persuade)
  Then pick a subgenre. → `genre.primary`, `genre.blend` (GenreRefs like `"P07/1.1"`). "You decide": propose a GenreRef; set it when the user agrees.
- B2 Which expectations of this genre do you want to keep (stick to what readers love about it), and which to break on purpose (twist or subvert)? Show `python tools/brief.py checklist <GenreRef>` items in two columns. Store picked **keys** (e.g. `"P07/1.1#M3"`) in `genre.keep` / `genre.break_on_purpose`; free text only if the user writes it.

**B-genre (BG1 to BG5).** The primary genre's core questions in order, minus any already asked (ending is F3, series A3); a blend gets the last one or two slots. Store as `genre_answers: {q: "Pxx/Qn", label, answer}`. Ask each in plain English:

| Pkg | Core questions, in order |
|---|---|
| P01 | Q5 how much is true and which parts are lived (memoir trigger); Q2 the one impossible thing and who accepts it as normal; Q4 what kind of narrator tells it and what they won't say; Q8 how simple vs. ornate the language should be; Q6 whether any non-English words stay untranslated |
| P02 | Q2 fair play (should the reader get all the clues to solve it too?); Q3 whether the culprit, method, and motive are known up front; Q4 the detective's biggest strength and flaw; Q9 realistic police/legal procedure vs. stylised (cinematic/dramatic) procedure; intensity |
| P03 | Q2 whether the reader knows who the villain is; Q4 the ticking clock and what happens at zero; Q5 what the hero stands to lose; Q6 what the villain actually wants; Q8 stylised (cinematic) vs. realistic institutions |
| P04 | Q2 how much of the threat the reader sees; Q4 where the threat comes from (supernatural, human, or unknown); Q7 whether comedy is part of the fear; Q8 why the main character refuses to believe it at first; intensity |
| P05 | Q1 the "novum" in a sentence (the one big "what if" sci-fi change); Q2 how hard the science is (strict real-world physics vs. soft/hand-waved); Q4 three limits of the tech/world and what using it costs; Q7 whether it's a warning, a thought experiment, or an adventure; Q10 tired clichés to avoid (save to F5 hate) |
| P06 | Q2 where the world comes from (invented, historical, or myth-based); Q3 magic rules (strict rules with a cost vs. mysterious/unexplained); Q4 what's at stake; Q5 if using a real myth, is it a direct retelling or just flavour; Q6 any fixed names, map details, or prophecy |
| P07 | Q2 what each lead wants, fears, and how they talk; Q3 what keeps them apart; Q4 whose point of view we see and how their voices differ; Q6 heat level (sweet/closed-door vs. explicit) and written consent on-page; Q7 whether family is involved on-page |
| P08 | Q2 place, time period, and languages spoken; Q3 any real historical figures and how much can be invented; Q5 how strict the historical accuracy should be; Q6 how the hero clashes with the period's norms; Q7 if alternate history, the one change from real history |
| P09 | Q1 reader age band and who actually buys it (parent, school, or kid); Q2 how simple the language and reading level should be; Q4 what the child protagonist wants right now; Q5 what adults are not allowed to do for the child; Q6 format (picture book, read-aloud, or rhyme) |
| P10 | **First: "Coach your own jokes first, or write jokes now?"**; Q1 kind of laughter (wordplay, absurdity, observational, dark, etc.); Q2 who or what is the target; Q3 how hard/edgy it hits; Q8 meant for the page or the stage |
| P11 | Q2 which epic or tradition and which telling/version; Q3 whose eyes we see it through and what that telling leaves out; Q5 language, register (everyday vs. formal tone), and glosses (whether unfamiliar words are explained); Q7 which generations and region; Q8 small-town tone |
| P12 | Q1 form (ghazal, free verse, sonnet, song, etc.); Q3 meant to be read silently, spoken aloud, or sung (and length); Q4 tune, metre (rhythm pattern), or syllable count; Q7 one concrete thing the reader senses (sees, hears, smells); Q8 what to imply rather than say outright |
| P13 | Q1 form (stage play, short film, web series, audio drama, etc.); Q3 script format and language; Q4 length and any hard time/page limit; Q5 the protagonist's unspoken want; Q7 any interactive branching choices |
| P14 | Q3 what real material/sources you have and what stays blank (memoir trigger); Q4 whether all facts are verified true; Q5 the central unanswered question; Q6 for an op-ed: main claim, biggest objection, and why it matters now; Q1 subtype (if open) |
| P15 | Q3 the one proposition (main promise) and the one action you want; Q8 campaign bible (any brand/campaign guide to follow); Q10 if influencer/creator content: paid, gifted, or organic, and disclosure label; Q12 if AI-made, should it say so?; Q9 festival tie-in (facts only) |

**Intensity:** "On the page, how much: none (kept off-page), implied (hinted at), or explicit (shown directly)? (violence, heat, gaali/swearing, whichever applies)". A dial, not a safety setting.

**C. Intent and purpose**
- C1 What should the reader feel at the end?
  - `love` (*śṛṅgāra* — warmth, romance, longing, or deep affection)
  - `laughter` (*hāsya* — amusement, joy, or comic relief)
  - `sorrow` (*karuṇa* — grief, empathy, or bittersweet ache)
  - `anger` (*raudra* — outrage, fire, or righteous fury)
  - `courage` (*vīra* — pride, determination, or heroic energy)
  - `fear` (*bhayānaka* — dread, tension, or fright)
  - `disgust` (*bībhatsa* — revulsion, shock, or recoil)
  - `wonder` (*adbhuta* — awe, curiosity, or amazement)
  - `calm` (*śānta* — peace, stillness, or acceptance)
  Then "In your own words?" → `effect`
- C2 What should they think or do afterwards? For an ad: the one action (E2: the one proposition / main promise). → `purpose.think_or_do`
- C3 How will you know it worked? (e.g., they share it, finish it in one sitting, click the link, or feel seen) → `purpose.success_test`

**D. Audience** (the reader)
- D1 Who reads it? Age band (`under 8`, `8 to 12`, `13 to 17`, `18 to 25`, `26 to 40`, `41 to 60`, `over 60`, `mixed`), background (e.g., students, parents, engineers), city or region. → `audience.age_band`, `.background`, `.region`
- D2 Which language, and how formal?
  - Language: `English`, `Hindi`, `Hinglish`, or another.
  - Formality: `casual` (everyday chatty, store `low`), `medium` (clear and natural, store `mid`), `formal` (polished/official, store `high`).
  - Script: `Latin` (ABC), `Devanagari` (अआइ), or `both`.
  - Code-mixing (blending languages): `none` (pure single language), `light` (occasional borrowed words), `native` (natural everyday mix).
  → `audience.language` (`en`, `hi`, `hinglish` or the user's word), `.formality`, `.script`, `.code_mix`
- D3 What do they already know about this subject, brand or story?
  - `never heard of it` (no background at all — store `unaware`)
  - `know the problem` (they feel the issue, don't know fixes exist — store `problem`)
  - `know solutions exist` (they know options exist, not yours — store `solution`)
  - `know this brand or story` (they're already familiar with you — store `product`)
  - `already want it` (ready to act or buy — store `most`)
  → `audience.awareness` (`unaware`, `problem`, `solution`, `product`, `most`)

**E. Background and context**
- E1 What facts about the world, characters, product or brand must the piece respect? Are any real people, brands or institutions in it? → `context.facts`, `.uploads`. Real names: add one card line ending "⚖️ Verify with CA/lawyer"; ask nothing more.
- E2 What must appear (specific facts, moments, or lines that cannot be left out)? → `context.must_include`
- E3 Earlier episodes, style guides, or references to attach? → `context.uploads`; a retelling's chosen telling → `context.telling_note`.

**F-a. How it is told**
- F1 Point of view (who tells it) and tense (when it happens)?
  - POV: `I` (first person — inside one character's head), `you` (second person — speaking directly to the reader), `he or she` (close third — following one character closely), `outside narrator` (omniscient/observer — sees everyone).
  - Tense: `past` (happened already), `present` (happening right now), `future` (will happen), `mixed` (shifts between times; for poem or song, ask "voice").
  → `pov`, `tense`
- F2 How much should I explain?
  - `lean` (trust the reader — show, don't spell everything out)
  - `balanced` (clear enough to follow, with room to infer)
  - `guided` (explain connections and context clearly so nothing is missed)
  → `explain_level`
- F3 How should it end?
  - `closed` (all main threads tied up)
  - `open` (leaves room for the reader to wonder)
  - `twist` (a final turn that reframes what came before)
  - `call to action` (asks the reader to do something next — stored as `call_to_action`)
  Genre labels (romance: wedding, promise, "for now") map to these; the label goes in `genre_answers`. → `ending`
- F4 Pace (how fast it moves)?
  - `slow burn` (takes its time building mood and detail — store `slow`)
  - `steady` (even, natural forward momentum — store `steady`)
  - `fast` (quick, punchy, little pause — store `fast`)
  (For poem or song, ask "tempo".) → `pace` (`slow`, `steady`, `fast`)

**F-b. Voice and symbols**
- F5 Paste writing you love and writing you hate (yours or others'). Which writers, films or voices do you want to echo or avoid? → `voice_samples` (never copied to `user_boundaries`)
- F6 Symbols: should meaning be `clear` (obvious on first read), `layered` (works on the surface and hints at deeper meaning), or `open` (left for the reader to interpret)? Any symbol you already intend, and what does it mean to you? → `symbols`

**G. Boundaries**
- GB1 "Anything you want kept out of this piece: words, tropes or topics? This is your list only; I add nothing. Write 'none' if there is nothing." → `user_boundaries`, verbatim. "none" is `[]`, not "you decide".
- GB2 (ads, or factual claims) "Which claims may the piece make, and what proves each? Paste your facts sheet. Anything outside it will be marked unverified." → `claims_allowed`

**H. Angle seed**
- H1 Do you already have an angle, opening hook, or image in mind? → `angle_seed`

## The memoir question

Ask it (one BG slot) when A1 is the memoir choice, `genre.primary` is P14/1.2 or P01/1.4, P01's mode answer is "autofiction", typed A1 reads as the user's life, or the user says yes to "Does this draw on real events from your own life?" (ask when unsure; unsure is never no).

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
- **Continuing:** one "Still true?" screen for `genre`, `audience`, `pov`, `tense`, `voice_samples`, `explain_level`, `symbols`, `user_boundaries`, `claims_allowed`, `context.facts` (Yes: `checkpoint_confirmed`). Re-ask `form`, `length`, `venue`, `purpose`, `effect`, `ending`, `pace`, `angle_seed`, `context.must_include` suggesting the old answer. **Always re-show permissions:** "Last time you said I may invent: … Still true?"

## The brief card

Fill the template (`python tools/brief.py new` prints it), run `python tools/brief.py validate brief.json`, fix every error. Show it on one screen (memoir answer after the form; samples cut to 120 characters), ending **[Looks right] [Change something]**.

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
