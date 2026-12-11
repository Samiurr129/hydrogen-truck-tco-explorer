# Study Guide: Hydrogen Truck TCO Explorer

For Samiur. Goal: explain every part of this project in plain words, from
memory, in an interview or a viva. Read the shortest summary first, then the
maths by hand, then the code patterns, then practise the questions.

## 1. The shortest summary to memorise

> I built a total cost of ownership model that compares diesel,
> battery-electric and hydrogen fuel-cell trucks for a small UK fleet. It
> adds up purchase price, infrastructure, energy, maintenance and fixed
> costs over 7 years, discounts future costs at 5%, subtracts the residual
> value, and divides by lifetime kilometres to get cost per km. In the
> baseline run at 80,000 km a year, diesel is £0.72/km, battery-electric
> is £0.88/km and hydrogen is £1.42/km. Sensitivity analysis shows the
> hydrogen price matters most, then annual distance, then vehicle price.
> There is no break-even in the ranges tested, and even free hydrogen
> leaves the fuel-cell truck at £0.83/km because the purchase price is so
> high. The tool is an interactive Streamlit app plus a command line
> version, with tests, and every assumption is stated with a range and a
> source basis.

Five numbers to hold in your head: **0.72, 0.88, 1.42, 0.83, 82,604**.
They are diesel, battery-electric and hydrogen cost per km, hydrogen cost
per km with free fuel, and the fuel-cell purchase price needed to match
diesel at £6 per kg.

## 2. Key concepts, step by step in plain words

1. **Total cost of ownership (TCO).** Everything a truck costs you while
   you own it, not just the sticker price. Cheap to buy can mean expensive
   to run.
2. **Cost per km.** Total cost divided by total kilometres. This is the
   fair unit because trucks are bought to move freight over distance.
3. **Discounting.** £1 next year is worth less than £1 today. Discounting
   shrinks future costs so they can be added to today's purchase price.
   The discount rate is the shrink speed. Higher rate, future savings
   count for less, which hurts trucks that save money later.
4. **Net present value (NPV).** The discounted total. Here NPV means total
   discounted cost, so lower is better.
5. **Residual value.** What the truck sells for at the end. It is money
   back, so it is subtracted, after discounting.
6. **Infrastructure share.** A depot charger site costs the same whether
   one truck or twenty use it. Dividing the site cost by fleet size shows
   why small fleets pay more per truck.
7. **Sensitivity analysis.** Change one input across a range, keep the
   rest fixed, and watch the answer. The tornado chart ranks inputs by how
   much they move the result. Longest bar, biggest lever.
8. **Break-even.** The input value where two options cost the same. If the
   lines never cross in the range tested, the honest answer is: no
   break-even in this range.
9. **Annualised cost.** The equal yearly payment with the same NPV. It
   turns one big number into a budget-friendly yearly figure.
10. **Assumption against measurement.** Every input here is an assumption
    with a range and a source basis. The output is only as good as those
    inputs, so the tool shows its workings instead of hiding them.

## 3. Maths by hand first

### Energy cost per km (one multiplication each)

```text
Diesel:           0.32 litres/km x £1.25/litre = £0.40/km
Battery-electric: 1.15 kWh/km    x £0.25/kWh   = £0.29/km
Hydrogen:         0.08 kg/km     x £9.00/kg    = £0.72/km
```

Say this out loud: hydrogen fuel alone costs more per km than the whole
diesel truck costs per km in the baseline run (£0.72 against £0.72). That
one line explains most of the result.

### The TCO formula with small numbers

A toy truck: price £100,000, running cost £20,000 a year, 2 years,
discount rate 10%, residual value £30,000, 50,000 km a year.

```text
Year 1 running cost discounted: 20,000 / 1.10        = £18,182
Year 2 running cost discounted: 20,000 / 1.10^2      = £16,529
Residual value discounted:      30,000 / 1.10^2      = £24,793

NPV = 100,000 + 18,182 + 16,529 - 24,793 = £109,918
Lifetime km = 50,000 x 2 = 100,000 km
Cost per km = 109,918 / 100,000 = £1.10/km
```

Check the direction of each term: price adds, running costs add but
shrunk, residual subtracts but shrunk. If you can do this example on a
whiteboard, you understand the whole model. The real model is the same
shape with 7 years and the running cost split into energy, maintenance
and fixed costs.

### The annuity shortcut

Adding the same annual cost discounted over 7 years at 5%:

```text
Annuity factor = (1 - 1.05^-7) / 0.05 = 5.79
```

So £10,000 a year for 7 years has an NPV of about £57,900, not £70,000.
In the code this is a loop summing `1 / (1 + r) ** year`, which gives the
same factor and is easier to explain than the closed form.

### Why higher annual distance helps expensive trucks

Purchase price is fixed. Spread £400,000 over more kilometres and the
capital cost per km falls. Fuel cost per km does not fall, because it
scales with distance. That is why the break-even chart lines slope down
and flatten: the fixed part dilutes, the variable part stays.

### The break-even solver

To find the fuel-cell price that matches diesel, the code uses bisection:
try the middle price between £0 and £1,000,000, check whether the
fuel-cell truck is now cheaper or dearer than diesel, keep the half that
still contains the crossing, and repeat 60 times. Each step halves the
search range, so the answer is precise to far below one penny. If even a
£0 truck cannot match diesel, the solver returns nothing and the app says
so plainly.

## 4. Shortest-form syntax for the core code patterns

Dataclass for assumptions (one object, named fields, no loose variables):

```python
@dataclass(frozen=True)
class Vehicle:
    name: str
    purchase_price_gbp: float
    energy_use_per_km: float
```

Copy with one field changed (the heart of every scenario):

```python
from dataclasses import replace
cheaper = replace(vehicle, energy_price_gbp=6.0)
```

Discount factor:

```python
def discount_factor(rate, year):
    return 1.0 / (1.0 + rate) ** year
```

Annuity factor as a loop:

```python
annuity = sum(discount_factor(r, y) for y in range(1, n + 1))
```

Cost per km identity:

```python
cost_per_km = npv / (annual_km * holding_years)
```

Break-even by interpolation between two points that straddle zero:

```python
fraction = abs(d0) / (abs(d0) + abs(d1))
x_cross = x0 + fraction * (x1 - x0)
```

Streamlit slider bound to a variable (the whole input pattern):

```python
annual_km = st.slider("Annual distance (km)", 20_000, 160_000, 80_000, 5_000)
```

Streamlit metric card:

```python
st.metric("Diesel", "£0.72 / km")
```

Plotly stacked bar (one trace per component):

```python
fig = go.Figure()
fig.add_bar(name="Energy", x=names, y=energy_values)
fig.update_layout(barmode="stack")
```

Pandas table out to CSV:

```python
pd.DataFrame(results).to_csv("outputs/results.csv", index=False)
```

## 5. How the files fit together

- `src/model.py` holds the maths only. No printing, no charts. This is
  what the tests test.
- `src/charts.py` turns model results into titled PNG charts.
- `src/main.py` is the command line tool. It parses arguments, runs the
  model, writes CSV, JSON and an HTML report.
- `streamlit_app.py` is the interactive demo. It collects sidebar inputs,
  calls the same `src/model.py` functions, and draws Plotly charts. One
  model, two front ends, so the numbers can never drift apart.
- `tests/test_model.py` checks the identities and directions that must
  always hold.

## 6. Likely interview questions with model answers

**Why TCO instead of purchase price?**
Because the powertrains trade capital cost against running cost. Diesel
is cheap to buy and dear to fuel; electric is the reverse. Only a
whole-life cost per km compares them fairly.

**Why discount, and why 5%?**
Money later is worth less than money now, and the purchase price is paid
today while fuel savings arrive over years. The Green Book social rate is
3.5%; a private fleet cost of capital is higher, so 5% is the baseline
and 2% to 9% is tested. The tornado chart shows the discount rate is the
least important input here, which is itself a useful finding.

**Your hydrogen price assumption drives everything. How do you defend it?**
By not defending a single number. The baseline is £9 per kg, the
sensitivity range is £6 to £14, the break-even chart runs £3 to £15, and
the solver states the vehicle price needed at any hydrogen price. The
conclusion is conditional and the conditions are printed next to it.

**Why is there no break-even? Is the model broken?**
No. Even at £0 per kg the fuel-cell truck costs £0.83/km against diesel
£0.72/km, because a £400,000 purchase price spread over 560,000 lifetime
km is about £0.64/km before fuel. The absence of a crossing is the
finding, and the solver quantifies what would create one.

**What did you leave out, and does it bias the result?**
Payload penalty, driver cost, downtime, grants and carbon price. Grants
and a carbon price would help zero-emission trucks; payload and downtime
penalties would hurt them. They are listed as limitations and would be
added as explicit scenarios, not hidden adjustments.

**How is the carbon figure calculated?**
Energy use per km multiplied by a published factor: DESNZ factors for
diesel (2.51 kg CO2e per litre) and grid electricity (0.207 kg per kWh).
Hydrogen uses an assumed 2.0 kg CO2e per kg for low-carbon supply. It is
a simplified comparison, not a life cycle assessment, and I say so.

**How do you know the code is right?**
Seven tests check identities that must hold for any inputs: cost per km
equals NPV over lifetime km, cheaper hydrogen lowers fuel-cell cost,
larger fleets spread infrastructure, higher distance lowers cost per km,
and the break-even interpolation. I also checked the energy cost per km
by hand against the chart.

**What would you do next?**
Add grant and carbon price scenarios, a payload penalty, price paths over
time instead of static prices, and a two-way sensitivity table for
hydrogen price against vehicle price, because one-at-a-time analysis
ignores interactions. Then validate assumptions against operator data
from the systematic review.

**How does this link to your doctoral research?**
My research covers hydrogen freight and zero-emission truck TCO. The
systematic review maps what the literature assumes and concludes. This
tool makes those assumptions runnable, so a reader can test how a
conclusion changes when an assumption changes. The tool does not report
review findings; it supports the same research question from the
modelling side.

## 7. Practise checklist

- [ ] Say the shortest summary out loud in under one minute.
- [ ] Do the toy truck example on paper without looking.
- [ ] Explain discounting to a non-technical person in two sentences.
- [ ] Run `python -m src.main` and point at where each README number
      appears in the output.
- [ ] Run `streamlit run streamlit_app.py`, move the hydrogen price
      slider to £4, and describe what changes and why.
- [ ] Explain the tornado chart: what a bar means, why hydrogen price is
      longest, why discount rate is shortest.
- [ ] Explain why fleet size helps battery-electric but not the others in
      this model.
- [ ] State three limitations and the direction each one biases the
      result.
- [ ] Run `python tests/test_model.py` and explain what two of the tests
      protect against.
- [ ] Answer every interview question above without reading, then check.
