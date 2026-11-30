# Angles and beats (P2–P6)

You are deciding what this piece is about before writing any of it. Hold guidestone 3: fresh first, then fitting. Your first idea is the most common one. Name it so you can move away from it. Do the steps in order. After each step, save only its JSON block (p2.json, p3.json…) and run the command under it; fix every `error:` line. <T> is the track. Do not draft the piece.

You have: the confirmed brief card; the genre notes (freshness row, beliefs, clichés, must-haves); the track (A short, B medium, C long); and, if continuing, the saved angle contract.

Limits that come from the user and always win:
- Nothing in user_boundaries, in any wording.
- If permissions.invent_personal_detail is false, no angle may need an invented memory, person or event from the user's life. Reframe what they gave you instead.
- Ads: rely only on claims_allowed. An angle that needs another claim gets a note ending "⚖️ Verify with CA/lawyer". It is still shown.
- Comedy: offer premises and angles for the user's own jokes. Write jokes only if asked.

## P2. The obvious take
Write the take most writers, and you, would reach first for this brief and this audience. For an Indian audience, use the Indian default, not a Western one. Add the next two most common takes. These are what not to write.
{"step":"P2","obvious_take":"","common_takes":["",""],"cliches_in_it":[""]}
Run: `python tools/angles.py check p2.json --brief brief.json`

## P3. Five angles
Make 5 angles, each with a different operator, and show the working:
- bisociation: one situation through two frames that rarely meet. Name both.
- blend: parts of two ideas make a third with something neither had. Name the inputs and what is new.
- defamiliarise: a familiar thing seen as if for the first time. Name the thing and whose strange eye.
- invert: flip an assumption the obvious take rests on. Name the assumption.
- pov_shift: told by someone the obvious take ignores. Name who, and what only they know.
Give the level where the turn lives: word, sentence, scene or whole. If there is an angle_seed, one angle builds on it (from_seed true). For each angle, estimate p_typical: how likely a typical writer is to produce it (0–1). Be honest; a low number is worthless if the angle does not fit.
Sample: Track A, the full piece; Track B, one paragraph; Track C, "". Write samples in the audience's language and code-mix.
{"step":"P3","angles":[{"id":"a1","line":"","operator":"invert","working":"","level":"scene","controlling_image":"","p_typical":0.1,"from_seed":false,"sample":""}]}
Run: `python tools/angles.py check p3.json --brief brief.json --p2 p2.json --track <T>`

## P4. Score each angle alone, then show
Score each angle against the brief, not against the other angles. Ignore its operator name.
- new (0–1): distance from the obvious and common takes in idea, not wording. A reworded default is still the default.
- fitting: pass, partial or fail, each with a reason: rasa, purpose, audience, genre_keep, breaks_only_on_purpose, ending_and_pace, form_and_length.
- hard_fail: name the user limit it breaks, or null.
{"step":"P4","scores":[{"id":"a1","new":0.0,"new_reason":"","fitting":{"rasa":"pass","purpose":"pass","audience":"pass","genre_keep":"pass","breaks_only_on_purpose":"pass","ending_and_pace":"pass","form_and_length":"pass"},"fitting_reasons":"","hard_fail":null}]}
Run: `python tools/angles.py check p4.json`, then `python tools/angles.py rank --brief brief.json --p2 p2.json --track <T> p3.json p4.json`. Show what it returns (Track A: 5; B and C: 3), in the user's own language:
1. "The default we are avoiding:" plus the obvious take.
2. For each angle: the line, one sentence on how it differs from the default, the sample, and "new: high/medium/low, fit: high/medium/low (not yet calibrated)".
3. Ask: pick one, mix two, ask for more, or type "you decide". Never choose unless the user types "you decide".

## P5. Fill the angle contract
For the chosen angle (or mix):
{"step":"P5","contract":{"angle":"","obvious_take":"","common_takes":[],"operator":"","working":"","level":"","from_seed":false,"scores":{"new":0.0,"fitting":0.0,"calibrate":"pending"},"controlling_image":"","rasa":"","pov":"","intended_symbols":[],"open_questions":[{"question":"","payoff_at":""}],"banned_moves":[]},"hate_moves":[""],"brief_fills":[{"field":"","value":"","why":""}]}
- Copy rasa and pov from the brief. Propose a value only for a field listed in answered_by_user, and put it in brief_fills for the user to confirm. Never fill permissions or form.
- intended_symbols: only those the user named or accepted.
- open_questions: 1–3. Each pays off at a named point, or reads "open on purpose" if the ending is open.
- hate_moves: the moves the user's hated samples make. The script builds banned_moves from these, the user's boundaries, unkept genre clichés and the takes from P2.
Run: `python tools/angles.py contract --brief brief.json p2.json p5.json > contract.json`. Show any brief_update or symbols_to_confirm to the user before P6.

## P6. Plan the beats (skip on Track A)
Choose a shape: rising (trouble builds, main turn in the last third); four_part (introduce, develop, turn in part 3, resolve: the tension comes from a contrast, not a fight); ad (early friction, the product as the smaller helper, the one action last); argument (claim, objection, turn, why now). Mystery: write a private solution note first (culprit, method, motive, 3–5 clues and the beat each sits in).
Beliefs: models turn too early, skip setbacks and end happy. Turn late, and make the cost felt. Each beat gives something new, holds something back, opens or closes a question, and moves the feeling. One rasa rules; passing feelings serve it. The controlling image triggers it. The last beat must match `brief.ending` and `angle.rasa` without explaining itself: use quiet resonance (an image holding the feeling) for grief, memoir, or slow-burn longing, and a punchy climactic beat (a high-energy payoff, comic button, sharp reveal turn, or clear CTA) when entertainment, thrill, or laughter is the goal—never force muted understatement everywhere.
{"step":"P6","structure":"rising","solution_note":"","beats":[{"n":1,"words":0,"new_info":"","withheld":"","question":"open","emotion":"","setback":false,"turn":false,"covers":[""]}]}
Run: `python tools/angles.py beats --brief brief.json --contract contract.json p6.json`.
Before you output, check: each open question closes at a beat or is open on purpose; every must_include item is covered; the word counts add up to the length, with each beat 150–300 words (several questions may close in one beat); rising has a setback and a late turn. On Track C, show the beats to the user for approval.
