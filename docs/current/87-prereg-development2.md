# Preregistration: Development-2 (doc 87)

Status: FROZEN before evaluation seeds 880–887 ran. Code:
`demo/development2_fixture.py`; core `cognition/development.py`
(sequential acceptance + backoff, off by default),
`ecology/organization.trial(accept=...)`. Engineering smoke on
870–871 only.

## Why

Doc 86 diagnosis (on spent seeds 862/867, exploratory): every split
trial improved error 2–4% for eleven windows but none cleared the
one-shot 5% bar. A sequential rule was designed AFTER seeing that
pattern, so it must be tested on fresh seeds.

The smoke also exposed a confound affecting doc 86: loop arms keep
the trained continuation of every rejected trial, so they train far
more than static arms (in a homogeneous world the loop never split
yet beat the monolith, 0.191 vs 0.229). Every comparison here is
therefore against **compute-matched** static baselines (-M arms:
extra training until total flops, measurement included, equal the
loop arm's on the same seed).

## Arms

CYBER (Cyber-1a): MONO, LATENT, LOOP1 (doc 83 rule), LOOP-SEQ
(sequential: keep after 4 consecutive trials each improving ≥ 1%,
besides the 5% bar; backoff after 6 attempts without ≥ 1% gain),
MONO-M and LATENT-M (matched to LOOP-SEQ).
HOMO (negative control, one identical mechanism for all ten
techniques): H-MONO, H-LOOP-SEQ, H-MONO-M (matched to H-LOOP-SEQ).
OVER (consolidation, start from ten single-technique cells):
OVER-STATIC, OVER-LOOP (LOOP-SEQ rule), OVER-STATIC-M (matched to
OVER-LOOP). Shared: 12 windows × 3 cycles, 4-cycle trials, cap 8,
hidden 8, lr 0.05.

## Predictions (paired over 8 seeds)

- **P1 control (matched):** LATENT-M < MONO-M on ≥ 6/8.
- **P2 stall fixed:** LOOP-SEQ ends with ≥ 2 cells on ≥ 7/8.
- **P3 organization pays at equal compute:** LOOP-SEQ < MONO-M on ≥ 6/8.
- **P4 no harm where division cannot help:** H-LOOP-SEQ error ≤
  1.02 × H-MONO-M on ≥ 6/8.
- **P5 consolidation:** OVER-LOOP ends with < 10 cells and error ≤
  1.05 × OVER-STATIC-M on ≥ 6/8.

Exploratory: LOOP-SEQ vs LOOP1 (smoke hinted sequential acceptance
may keep weaker partitions), LOOP-SEQ vs LATENT-M, unmatched
comparisons (reported to show the size of the doc 86 confound),
which operations were kept.
