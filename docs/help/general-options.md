# General options

Two boxes that act on every chart, each nation's and the comparison: **TTM % change** and **Use End date exchange rates**. They stand after the Measure block on a nation's tab and after the comparison's own blocks on the Compare tab, and are one choice for all the tabs: ticked on one, a box is ticked on the others.

## TTM % change

Ticked, every curve is drawn as its change over the twelve months to each date in place of the curve itself: its value against its value on the same calendar day a year before (28 February for 29 February), a stepped series' the value then in force. On a nation's chart the changes are drawn in up to three units, each on an axis of its own:

- on the left, in percentage points, the yields, the policy rate, inflation and the mortgage rates; the spreads too, their labels and read-out in points, as a spread is quoted;
- on the right, in per cent, debt, GDP, interest, the price index, the population, the share prices and the exchange rates, all on one axis, so that their rates of growth can be read against each other. Under [% of GDP](?help=percent-of-gdp) the amounts' changes are in percentage points of GDP, on the right axis, and the others' in per cent on an axis outside it;
- in the chart's currency, the two curves of the [balance of payments](?help=payments) and, in blue, their balance, on an axis of their own: above zero the balance rose over the twelve months, below it fell.

Large changes in per cent are drawn as multiples, described below.

The chart is read from a year before the Start date, so the window's first year has its change; with the automatic start, the window begins a year after the last curve does. The title ends ", TTM % Change", ", TTM Change" or, with both kinds drawn, ", TTM Changes". The U.S. target range is its midpoint. A stretch carried on to today with the [projections](?help=projections) stays faint, its line label marked "≈". The read-out, Export chart and the line labels give the changes.

Each axis fits the changes drawn on it, so Min, Max, Top and Bottom are set aside while the box is ticked, their fields greyed and their values kept; a zoom or a pan on the chart moves the dates alone. The [regression segments](?help=regression) are not drawn on the changes, and their box is greyed.

On the [Compare tab](?help=compare) each nation's change is compared, in the units given there.

## Large percentages drawn as multiples

On an axis in even steps, one curve at 7,000 % flattens every other. So changes and differences in per cent that go far are drawn as multiples, on a logarithmic axis: 0.1x is −90 %, 1x is 0 %, 2x is +100 %, 10x is +900 %, then 100x, 1Kx (a thousand times), 1Mx. It applies to a TTM % change, here and on the Compare tab, and to the percentages above or below a [base nation](?help=compare). The axis is named for what 1x is: "Multiple of a Year Earlier (Log Scale)", "Multiple of Canada (Log Scale)".

The curves of one kind are judged together: on the Compare tab the measure compared; on a nation's chart debt, GDP, interest, the price index, the population, the share prices or the exchange rates. They are drawn as multiples when more than a quarter of them go above 200 % or below −50 % anywhere between the Start and End dates, and none of them is ever at −100 % or below, which a logarithmic axis can't show. Exactly 200 % and exactly −50 % don't count, nor does the base nation's flat line. This is worked out at every drawing, so another window, another nation ticked or a refresh can change the axis.

[Settings](?help=settings) can change the three figures, and at a share of 100 % nothing is drawn as multiples.

The multiples take the right axis. On a nation's chart, curves in per cent that stay in even steps are then on the left axis; when yields or rates are drawn, whose changes in percentage points take the left, they have an axis of their own next outside the right one. Curves in another unit take the left axis when it is free, and otherwise an axis outside the others. The legend then says after each name which axis it is on: "(left axis)", "(right axis)", "(outer right axis)", and "(middle right axis)" where there are three on the right. Where every curve is a multiple, both sides show the same axis and the legend says nothing.

The line labels and the read-out give both, "8.1x (+710%)". Export chart writes the per cent. Differences in percentage points, yields, rates and shares of a total are never drawn as multiples.

## Use End date exchange rates

Ticked, as at first, every amount drawn in another currency than its own (a nation's chart in the [master currency](?help=master-currency), the amounts and balances compared) is converted at one rate, the End date's: the latest on or before it. A curve then keeps its shape whatever currency it is drawn in.

Unticked, each amount is converted at its own date's rate: the rate in force that day, or, before the first rate there is, the first. The curves then move with the exchange rate from day to day, and show what the amounts were worth in that currency at the time. Canada's debt in US dollars falls in 2015 because the Canadian dollar did. The daily rates begin in 1971; before them the rates are monthly or yearly averages, or official parities. A euro nation's amounts before 1999 go by the currency it had then, France's by the franc, Italy's by the lira, and the European Union's by the ECU.

- [Inflation adjusted](?help=constant-prices) amounts are converted at the average rate of their month, since the price index they are adjusted by is monthly. With [Daily values](?help=daily) each month's average stands at its middle and is filled in between, as the index is.
- A TTM % change is the same in any currency at one rate, so with this box ticked the master currency changes only the balance of payments' changes, and its box is greyed without them. Unticked, a TTM % change includes the currency's own over the twelve months, and the axis says which currency it is in.
- The growth of the [regression segments](?help=regression) is then the amount's and its currency's together. Where the dates shown span 84 months or fewer they follow the rate from day to day, so they can be short; over more, they are fitted to one figure a month.
- A Top or Bottom typed in another currency is converted at the End date's rate either way, being one number. The [shares of the nations' total](?help=compare) always use each date's rates, or at constant prices the End date's.

The axis says how the amounts were converted ("at each date's rate", "at each month's average rate"), and the message log gives each currency's first rate and the End date's. The box is greyed while no amount drawn is converted.

## On the command line

`--ttm` draws the changes, on every chart; `--no-ttm` does not, as at first. `--no-end-rates`, at least `--no-end-r`, converts each amount at its own date's rate; `--end-rates` is as at first. `--end:DATE` stays the End date.
