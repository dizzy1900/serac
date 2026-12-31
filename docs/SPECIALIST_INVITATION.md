# Inviting the specialist: page for the owner

An AI agent wrote this page. Nothing has been sent and nobody has been contacted. The brief itself is [`SPECIALIST_REVIEW.md`](SPECIALIST_REVIEW.md).

## Steps

1. **Choose a person** who works on depth-averaged models of debris flows or rock avalanches. Avoid authors of papers on the Langtang event: they know its outcome. Authors of a model that serac compares itself
   with can judge the solver, but ask somebody else about the benchmark.
2. **Send the invitation below.** Attach nothing and link nothing: the project's front page tells how the flow and the model did at Langtang.
3. **When they agree,** ask what they already know about that event, and note the answer with its date. Agree on fee, dates and whether their name may be published.
4. **Make the folder for part 1** with the commands below and send it as a zip file. Never send a link to the repository at this stage.
5. **When their answers to part 1 are in,** save them unchanged with the date. Only then send the address of the repository, for part 2.
6. **Do not ask this person to draw the source outlines,** and do not ask whoever draws them for this review. The review shows how the model errs, and the outlines must be drawn without knowing that.
   That person gets [`SOURCE_OUTLINES.md`](SOURCE_OUTLINES.md) as a file and nothing else.

The answers settle Q3, Q5 and Q10 of [the page of owner's decisions](OWNER_DECISIONS.md) and help with Q2, Q4 and Q11. The decisions stay yours: an agent may turn them into changes, but only after you have said so.

## The invitation

Fill in what stands in square brackets. The times are guesses: let them correct you.

> **Subject:** Paid review of an open-source runout model, about [two to three] days
>
> Dear [name],
>
> I run serac, an open-source model of rock and ice avalanches that turn into debris flows and floods. I am looking for a specialist in runout modelling to tell me whether its runout part is sound. I am writing to you because of [their paper or
> model, and what in it fits].
>
> You should know one thing first. AI agents wrote the code, the tests and all the reviews so far. No person who knows the field has checked any of it. The model is not validated and nobody uses it. I would rather hear now that it is not good
> enough than spend computing time on it.
>
> I would ask you six questions, with two or three files for each: whether the numerical scheme is good enough with its known faults, whether our benchmark is fair, what evidence is enough where a fault cannot be measured, which version
> of the river bed to use, which cell size, and whether to fill false pits in the terrain. A shorter second part follows. A few pages of answers are enough. You can also run a small case yourself, with one command.
>
> - **Time:** about [two to three] days, between [start date] and [end date]. If you have only one day, two of the questions matter most.
> - **Fee:** [amount and currency], paid [when and how]. [Or: I cannot pay a fee, but I can offer ...]
> - **Your name:** I would like to publish your answers with your name. If you prefer, I leave it out.
>
> The first part has to be answered without knowing how the avalanche at Langtang Lirung, Nepal, on 26 August 2026 went. So please do not look up how fast or how far that flow travelled, or open the project's website, before you have sent it. If you already
> know, or have worked on that event, just tell me. It may not matter.
>
> Please also tell me if you have an interest in a competing model, or work on Chamoli, Blatten, Piz Cengalo-Bondo, Kolka, Aru or Flat Creek.
>
> If this interests you, I will send a ten-minute brief and a small folder of files. If you cannot do it, I would be glad of the name of somebody who could.
>
> Kind regards,
> [your name]
> [how to reach you]

## Making the folder for part 1

Run this at the root of a clone of the repository. It writes `build/specialist-review.zip` (git ignores `build/`). Every file comes from one fixed commit that holds pull requests 40 and 43, so later work does not change
what the specialist sees. The passages that tell how Langtang went are cut out.

```bash
git fetch origin
C=006aa48d69715a5e3d49460b40ec58c1399f9d14
D=build/specialist-review
R=src/serac/models/runout
mkdir -p $D/{solver,benchmark,faults,bed,pits} $D/$R
get() { git show "${C}:$1" > "$D/$2"; }
get docs/adr/ADR-0022-runout-slopes-corners-and-velocity-head.md solver/ADR-0022.md
get docs/adr/ADR-0025-runout-depth-slopes.md solver/ADR-0025.md
get docs/adr/ADR-0026-runout-pressure-at-faces.md solver/ADR-0026.md
get docs/adr/ADR-0030-corner-falls-and-staircase-banks.md solver/ADR-0030.md
get tests/unit/models/test_runout_solver_acceptance.py solver/tests_acceptance.py
get tests/unit/models/test_runout_solver_channels.py solver/tests_channels.py
get reports/runout/ARRIVAL_EFFECTS.md faults/ARRIVAL_EFFECTS.md
get reports/runout_bed/DESIGN.md bed/DESIGN.md
get reports/runout_bed/l11_profiles.csv bed/l11_profiles.csv
get reports/v_valleys/RESULTS.md pits/RESULTS.md
get reports/runout_benchmark/solver_gates.json benchmark/CONDITIONS.json
get src/serac/__init__.py src/serac/__init__.py
get src/serac/models/__init__.py src/serac/models/__init__.py
for f in params solver solver_kernel; do get $R/$f.py $R/$f.py; done
get LICENSE LICENSE
git show "${C}:reports/runout_benchmark/PREREGISTRATION.md" | sed -e '/^## 15\. /,/^## 16\. /{/^## 16/!d;}' \
  -e '/^1\. \*\*Langtang arrivals are known/,/^2\. \*\*Fitted/{/^2\. /!d;}' \
  -e 's/ Nothing tests two hours and.*$//' -e '/^  after it has turned into a flood\.$/d' > $D/benchmark/RULES.md
git show "${C}:reports/runout_benchmark/AMENDMENTS.md" | sed -e '/^\*\*A39\./,/^\*\*A41\./{/^\*\*A41/!d;}' \
  -e '/^\*\*D19\./,/^\*\*D20\./{/^\*\*D20/!d;}' > $D/benchmark/AMENDMENTS.md
git show "${C}:reports/runout_bed/RESULTS.md" | sed '/^## 8\. /,/^## 9\. /{/^## 9/!d;}' > $D/bed/RESULTS.md
git show "${C}:docs/adr/ADR-0032-false-pits-in-crossing-valleys.md" | sed '/^\*\*What this means for rule R8/,/^### Order of the steps/{/^###/!d;}' > $D/pits/ADR-0032.md
sed 's/ \*(Owner: start with.*$//' docs/SPECIALIST_REVIEW.md > $D/BRIEF.md
awk '/^```python/{f=1;next} /^```/{f=0} f' docs/SPECIALIST_REVIEW.md > $D/case.py
(cd build && rm -f specialist-review.zip && zip -qr specialist-review.zip specialist-review -x '*__pycache__*')
```

After the fetch it prints nothing if all went well. Look through the folder once before you send it: no file may be empty. If either pull request changes its conclusions before then, ask an agent to move the commit and to check the cuts again.
