# Circular hub model

A small agent-based model, written in Python with Mesa, that asks one question:
how much does a regional storage hub help match salvaged building material with
the projects that need it?

**This is a learning prototype. All inputs are illustrative and nothing is
calibrated to real data, so read the results as model behaviour, not forecasts.**

## How it works

One step is one week and a run lasts 156 weeks. There are three types of agent
in a 100 x 100 km region:

- **Demolition sites** (60) release material for 2 to 8 weeks.
- **Projects** (60) need a given tonnage, of a minimum quality, by a due week.
- **One hub** in the centre stores unclaimed material.

Each week:

1. Sites release material.
2. The most urgent project chooses first, taking the nearest suitable material
   within 60 km, either straight from a site or from the hub.
3. Leftover material goes to the hub. What does not fit is recycled, and so is
   anything stored for more than 26 weeks.
4. Projects at their deadline buy new material for any shortfall.
5. Adoption, the share of projects willing to try reuse, is updated.

Step 5 is a simple system dynamics feedback. Adoption is a stock that drifts
towards the fill rate that reuse projects actually achieved:

    adoption += learning_rate * (fill_rate - adoption)

## Results

Means of 100 runs. Every scenario uses the same 100 seeds, so it faces the same
sites and projects.

| Scenario | Demand met by reuse | Gain vs no hub (95% CI) | Tonne-km per tonne reused |
|---|---|---|---|
| No hub | 22.5% | - | 36 |
| Early sourcing (8 weeks) | 39.5% | +17.0 ± 1.0 points | 36 |
| Hub (300 t) | 50.5% | +27.9 ± 1.2 points | 80 |
| Hub + early sourcing | 56.1% | +33.6 ± 1.4 points | 74 |

![Effect of hub capacity](results/capacity_sweep.png)

In this model the hub raises reuse most, but more than doubles transport per
tonne reused. Extra capacity brings little beyond about 500 to 800 tonnes.

## Run it

    pip install -r requirements.txt
    python -m pytest
    python run.py

The tests check that material is conserved every week, that the hub never
exceeds its capacity, and that runs are reproducible.

## Limitations

- One generic material; no costs, emissions or vehicle limits.
- Straight-line distances.
- With early sourcing, projects store material on site at no cost.
- Hub transport includes material that is later recycled unused.
- Adoption depends only on past fill rates, not on price, regulation or trust.

## Acknowledgement

Developed with AI assistance (Claude).
