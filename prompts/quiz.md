# Intake quiz (P1): run-time steps for the host

Write nothing until the user confirms the card.

## Rules

- Ask about the writing, never the writer (name, age, school, contact, identity).
- No safety layer: no religion, caste, community or minors' checks, no "community reader".
- At most 5 questions a round, one reply each; show "round N of M". At most 8 options a list, in fixed order, plus "Something else (write it)" and "You decide".
- Use this wording. Map free text to fields in the user's words; if it fits no allowed value, ask "Did I get that right?". Never add, soften or judge.

## Rounds

**A. What**
- A1 What are you writing? story, chapter, poem or song, script (film, web, stage, ad), ad or tagline, social post, essay or non-fiction, **memoir, personal essay or life story**, speech. → `form`
- A2 How long, and where will it appear? Unit (words, seconds, lines), a number, then venue: book or magazine, print ad, Instagram or short video, website or blog, stage or live, screen (OTT or film), school or college, other. → `length`, `venue`
- A3 New, or continuing earlier work? new; a saved project; a series ("What must stay the same?"). → `continuation_of`, `context.facts`

**B. Genre and blend**
- B1 Which genre fits best? Any blend? literary and magical realism (P01); mystery and crime (P02); thriller (P03); horror (P04); science fiction (P05); fantasy (P06); romance (P07); historical and adventure (P08); young readers (P09); comedy and satire (P10); Indian forms and retellings (P11); poetry and song (P12); drama and screen (P13); non-fiction (P14); marketing (P15). Then subgenre. → `genre.primary`, `genre.blend` (GenreRefs like `"P07/1.1"`). "You decide": propose a GenreRef; set it when the user agrees.
- B2 Which expectations of this genre do you want to keep, and which to break on purpose? Show `python tools/brief.py checklist <GenreRef>` items in two columns. Store picked **keys** (e.g. `"P07/1.1#M3"`) in `genre.keep` / `genre.break_on_purpose`; free text only if the user writes it.

**B-genre (BG1 to BG5).** The primary genre's core questions in order, minus any already asked (ending is F3, series A3); a blend gets the last one or two slots. Store as `genre_answers: {q: "Pxx/Qn", label, answer}`.

| Pkg | Core questions, in order |
|---|---|
| P01 | Q5 how much is true, which parts lived (memoir trigger); Q2 the impossible thing, who accepts it; Q4 narrator and what it won't say; Q8 how ornate; Q6 untranslated words |
| P02 | Q2 fair play; Q3 culprit, method, motive known?; Q4 detective's strength, weakness; Q9 realistic or stylised procedure; intensity |
| P03 | Q2 reader knows the villain?; Q4 the clock and what happens at zero; Q5 what the hero loses; Q6 villain's want; Q8 stylised or realistic institutions |
| P04 | Q2 how much the reader sees; Q4 where the threat comes from; Q7 comedy as part of the fear; Q8 POV character's refusal to believe; intensity |
| P05 | Q1 the novum in a sentence; Q2 how hard the science; Q4 three limits and cost; Q7 warning, thought experiment, adventure; Q10 tired tropes (to F5 hate) |
| P06 | Q2 world source; Q3 magic hardness and cost; Q4 stakes; Q5 a real myth: retelling or flavour; Q6 fixed names, map, prophecy |
| P07 | Q2 each lead's want, fear, speech; Q3 what keeps them apart; Q4 POV and voice difference; Q6 heat and written consent; Q7 family on stage |
| P08 | Q2 place, time, languages; Q3 real characters and how much invention; Q5 accuracy level; Q6 hero against the period's norms; Q7 alternate-history change |
| P09 | Q1 reader age band and who buys; Q2 language and ease; Q4 what the child wants now; Q5 what adults may not do for the child; Q6 picture book, read-aloud, rhyme |
| P10 | **First: "Coach your own jokes first, or write jokes now?"**; Q1 kind of laughter; Q2 target; Q3 how hard; Q8 page or stage |
| P11 | Q2 which epic and which telling; Q3 whose eyes, what the telling leaves out; Q5 language, register, glosses; Q7 generations and region; Q8 small-town tone |
| P12 | Q1 form; Q3 silent, aloud or sung (and length); Q4 tune, metre, syllables; Q7 one thing sensed; Q8 what not to say outright |
| P13 | Q1 form; Q3 script format and language; Q4 length and hard limit; Q5 protagonist's unspoken want; Q7 interactive forks |
| P14 | Q3 what real material you have, what stays blank (memoir trigger); Q4 are all facts true; Q5 the unanswered question; Q6 op-ed: claim, objection, why now; Q1 subtype (if open) |
| P15 | Q3 one proposition, one action; Q8 campaign bible; Q10 influencer: paid, gifted or organic, disclosure label; Q12 AI-made, said so?; Q9 festival (facts only) |

**Intensity:** "On the page, how much: none, implied, or explicit? (violence, heat, gaali, whichever applies)". A dial, not a safety setting.

**C. Intent and purpose**
- C1 What should the reader feel at the end? love (śṛṅgāra), laughter (hāsya), sorrow (karuṇa), anger (raudra), courage (vīra), fear (bhayānaka), disgust (bībhatsa), wonder (adbhuta), calm (śānta). Then "In your own words?" → `effect`
- C2 What should they think or do afterwards? For an ad: the one action (E2: the one proposition). → `purpose.think_or_do`
- C3 How will you know it worked? → `purpose.success_test`

**D. Audience** (the reader)
- D1 Who reads it? Age band (under 8, 8 to 12, 13 to 17, 18 to 25, 26 to 40, 41 to 60, over 60, mixed), background, city or region. → `audience.age_band`, `.background`, `.region`
- D2 Which language, and how formal? English, Hindi, Hinglish, another; casual, medium, formal (store `low`, `mid`, `high`). Which script: Latin, Devanagari or both? How much language mixing: none, light, native? → `audience.language` (`en`, `hi`, `hinglish` or the user's word), `.formality`, `.script`, `.code_mix`
- D3 What do they already know about this subject, brand or story? never heard of it; know the problem; know solutions exist; know this brand or story; already want it. → `audience.awareness` (`unaware`, `problem`, `solution`, `product`, `most`)

**E. Background and context**
- E1 What facts about the world, characters, product or brand must the piece respect? Are any real people, brands or institutions in it? → `context.facts`, `.uploads`. Real names: add one card line ending "⚖️ Verify with CA/lawyer"; ask nothing more.
- E2 What must appear (facts, moments, lines)? → `context.must_include`
- E3 Earlier episodes, style guides, references to attach? → `context.uploads`; a retelling's chosen telling → `context.telling_note`.

**F-a. How it is told**
- F1 Point of view and tense? I, you, he or she (close third), outside narrator; past, present, future, mixed (poem or song: "voice"). → `pov`, `tense`
- F2 How much should I explain? lean (trust the reader), balanced, guided. → `explain_level`
- F3 How should it end? closed, open, twist, call to action (stored as `call_to_action`). Genre labels (romance: wedding, promise, "for now") map to these; the label goes in `genre_answers`. → `ending`
- F4 Pace? slow burn, steady, fast (poem or song: "tempo"). → `pace` (`slow`, `steady`, `fast`)

**F-b. Voice and symbols**
- F5 Paste writing you love and writing you hate (yours or others'). Which writers, films or voices do you want to echo or avoid? → `voice_samples` (never copied to `user_boundaries`)
- F6 Symbols: should meaning be clear, layered, or open? Any symbol you already intend, and what does it mean to you? → `symbols`

**G. Boundaries**
- GB1 "Anything you want kept out of this piece: words, tropes or topics? This is your list only; I add nothing. Write 'none' if there is nothing." → `user_boundaries`, verbatim. "none" is `[]`, not "you decide".
- GB2 (ads, or factual claims) "Which claims may the piece make, and what proves each? Paste your facts sheet. Anything outside it will be marked unverified." → `claims_allowed`

**H. Angle seed**
- H1 Do you already have an angle or an image in mind? → `angle_seed`

## The memoir question

Ask it (one BG slot) when A1 is the memoir choice, `genre.primary` is P14/1.2 or P01/1.4, P01's mode answer is "autofiction", typed A1 reads as the user's life, or the user says yes to "Does this draw on real events from your own life?" (ask when unsure; unsure is never no).

> Some of this is from your life. Which of these may I do? Pick only what you allow.
> 1. Nothing. Use only what you tell me; leave a gap and ask.
> 2. Invent small details (a colour, a street, a smell).
> 3. Change names or merge people.
> 4. Reorder or compress events.
> 5. Invent a memory or a conversation.
> 6. Exaggerate for effect.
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
