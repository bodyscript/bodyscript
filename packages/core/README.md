# bodyscript-core

> The data science core of BodyScript, written by Faraz Faiyazazar and packaged as `bodyscript_core`
> (decision D15). Module names changed in the monorepo; see *What's in this folder* below.

Most fitness apps give everyone roughly the same plan. We wanted to do better, so for our capstone project at
Cyprus International University we built an app that starts from something real: your **InBody 270** body
composition sheet.

You take a photo of the sheet (or upload the PDF), and the app reads your numbers, checks that they make
sense, works out how much you should eat, and builds a workout and meal plan around your body.

This README covers the **data science side** of the project: everything from reading the sheet to producing
the final plan.

## How it works

Here is what happens after a user uploads their sheet:

1. **Reading the sheet.** For PDFs we pull the text out directly. For photos we first clean the image with
   OpenCV (flatten the page, straighten it, improve the contrast) and then read it with Tesseract OCR. Both
   English and Turkish sheets work.
2. **Checking the numbers.** Body composition values are connected: weight should equal fat mass plus
   fat-free mass, for example. We use these relationships to catch and fix reading mistakes. Anything still
   missing or suspicious is flagged so the user can confirm it.
3. **Nutrition targets.** From the BMR on the sheet we calculate daily energy needs, adjust them for the
   user's goal, and split them into protein, fat and carbs. Protein is based on lean mass, and calories never
   go below BMR.
4. **The plan.** Gemini writes the workout and meal plan. It only picks exercises from an approved list of
   504, and it takes the user's age, body fat, weaker body parts, injuries, diet and allergies into account.
5. **Safety check.** Before anything reaches the user, our code checks the plan: the number of days and
   sets, calories and protein, and whether any meal breaks the user's diet or contains something they're
   allergic to. If something is wrong, the AI gets the problem back and tries again (up to 3 times).
6. **The result.** Everything comes back as one JSON object, and every exercise includes two pictures and
   step-by-step instructions.

## Getting started

From the repository root (see the root README for prerequisites):

```bash
uv sync
uv run pytest
uv run python -m bodyscript_core.pipeline packages/core/evaluation/fixtures/pdf/InBody270_sample_1.pdf --no-plan
```

Put `GEMINI_API_KEY` in a `.env` file at the repository root (never commit it) to generate AI plans.

## For the backend

There are two functions you'll need:

```python
from bodyscript_core import process, process_data

result = process("path/to/sheet.jpg", answers)  # when the user uploads a photo or PDF
result = process_data(inbody_values, answers)  # when the user has corrected flagged values
```

Both return the same kind of result. `output.json` shows a complete example.

They never crash on bad input. Instead, the result's `error` field explains the problem in a sentence you
can show to the user, for example "Please upload a PDF or a photo (JPG, PNG or HEIC) of your InBody sheet."
or "'goal' must be one of: lose_fat, maintain, gain_muscle." The answers are checked first, so the user
doesn't wait for the photo to be read just to see a typo.

Accepted files: PDF (including scanned PDFs), JPG, PNG, HEIC (iPhone), WEBP, BMP and TIFF. File endings in
capital letters are fine, and sideways photos are turned the right way automatically.

Small differences in the answers are fixed for you (`" Moderate "` becomes `"moderate"`, `"3"` becomes `3`,
`"nuts, dairy"` becomes `["nuts", "dairy"]`), and InBody values sent back from a form as text (`"46,5"`) are
turned into numbers.

### Running it on a server

- **It's slow by web standards.** Reading a photo takes about 15–30 seconds, and the AI plan can take from
  20 seconds up to a few minutes when Gemini is busy. Run `process()` as a background job and let the app
  check back for the result, instead of waiting inside one web request.
- **Install Tesseract with Turkish on the server too.** On Ubuntu/Debian:
  `apt-get install tesseract-ocr tesseract-ocr-eng tesseract-ocr-tur`
- **Set `GEMINI_API_KEY` as an environment variable** on the server. The `.env` file is only for local
  development, and it never overrides a real environment variable.
- **The free Gemini tier is for testing only.** It allows about 20 requests per model per day, and Google
  may use the data to improve its products. Use the paid tier before real users send their health data.
- The code finds its own files (`data/exercises.json`, `.env`) next to itself, so it works no matter which
  folder the server runs it from.

## For the mobile app

The questionnaire needs to collect these answers:

| Field | Possible values |
|---|---|
| `activity` | `sedentary`, `light`, `moderate`, `active`, `very_active` |
| `goal` | `lose_fat`, `maintain`, `gain_muscle` |
| `experience` | `beginner`, `intermediate` |
| `equipment` | `gym`, `home` |
| `days_per_week` | 2 to 6 |
| `injuries` | free text, or `"none"` |
| `diet` | `none`, `vegetarian`, `vegan`, `halal`, `pescatarian` |
| `allergies` | a list, e.g. `["nuts", "dairy"]` (nuts, dairy, eggs, gluten, fish, shellfish, soy) |

And this is what you'll get back:

- **`inbody`**: the values read from the sheet, plus muscle per body part (`segmental_lean`) and any weaker
  areas (`weak_parts`, e.g. `["legs"]`).
- **`flags`**: values the user should check. While this list isn't empty, no plan is made, so this is where
  the "please confirm your values" screen comes in.
- **`nutrition`**: daily calories, protein, fat and carbs.
- **`plan`**: the training days (exercises with sets, reps, pictures and instructions, plus cardio when
  needed) and the meals.
- **`plan_error`**: a message if the AI couldn't create a plan right now. The nutrition targets are still
  there, so the app can show those and ask the user to try again later.
- **`error`**: `null` when everything went fine. Otherwise a short message for the user (wrong file, sheet
  could not be read, wrong answers), and the other fields are empty.

## What's in this folder

- `src/bodyscript_core/pipeline.py` ties everything together (`process`, `process_data`)
- `src/bodyscript_core/extraction/` reads the values from PDFs and photos (`inbody270.py`, `preprocess.py`)
- `src/bodyscript_core/validation.py` checks the values and the questionnaire answers
- `src/bodyscript_core/nutrition.py` calculates the nutrition targets
- `src/bodyscript_core/planning/` builds the prompt and the plan (`generator.py`) and checks it (`safety.py`)
- `src/bodyscript_core/llm/` talks to the AI models behind one interface, with retries and backup models
- `scripts/build_exercises.py` builds our exercise list from the exercise database in `data/`
- `evaluation/` has the evaluation scripts, the sample sheets and photos (`fixtures/`) and the saved results
- `tests/` has the unit tests (`uv run pytest`)

## How well it works so far

- **Sample PDFs:** all 9 values read correctly on all 5 sheets.
- **Phone photos:** 38 of 45 values (84%) on five photos of a printed sheet, taken from different angles
  and in different light.
- **A real Turkish sheet:** all 9 values read correctly from a phone photo.
- **AI plans:** all 5 test profiles passed the safety check on the first try.

## Good to know

- Only **InBody 270** sheets are supported for now. Other brands, like Tanita, use a different layout.
- Real sheets are personal health data. We keep them in `evaluation/real/`, which Git ignores, so they never
  end up on GitHub.
- The five sheets in `evaluation/fixtures/pdf/` are made-up samples, not real people.
- On photos, the per-body-part values are only used when we can read them reliably. Otherwise
  `weak_parts` stays empty rather than guessing.
- The allergy check looks for common food words. It won't catch every hidden ingredient, so users with
  allergies should still check what they eat.
- Exercise pictures and instructions come from the
  [Free Exercise DB](https://github.com/yuhonas/free-exercise-db), which is public domain.
- This is a student project, not medical advice. A trainer or dietitian should look over a plan before
  anyone follows it.
