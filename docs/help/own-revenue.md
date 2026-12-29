# As % of own revenue (--own-revenue)

Debt and interest drawn as a percentage of what the government that owes them took in over the same twelve months, rather than of the nation's GDP. Under [As % of GDP](?help=percent-of-gdp) every level of government is divided by the one GDP of the nation, which says little of what a province or a city can carry. Here each level is divided by its own government's revenue.

## What is divided by what

- **[Each level ticked](?help=levels)**, its debt and its interest, by that level's revenue: federal debt by the federal government's, provincial by the provinces'.
- **The aggregate** by general government's, all levels together.
- **Two levels together** (Non-federal, State & Local) by the revenue of the two, what each pays the other counted once. It is less than the two added up.
- South Africa's debt and interest are its national government's, and Mexico's interest its federal government's, so that government's revenue divides them. Mexico's public sector debt, which includes state companies', has no revenue to go with it and is not drawn.
- **GDP, the listed companies' value and the balance of payments** are no government's. They are not drawn, and their boxes are greyed.

## What revenue is

Everything a government receives: taxes, social contributions, sales, property income, and **what other governments pay it**. A province's transfers from Ottawa are part of the province's revenue. So the levels' revenues add up to more than general government's, in which payments between governments cancel out.

An example, at 2026-06-30: U.S. federal debt was 659% of the federal government's revenue, and state and local governments' debt 85% of theirs. As shares of GDP they were 121% and 11%.

## Where the figures come from

- **United States:** the Bureau of Economic Analysis's total receipts, from 1929, by the quarter since 1947. State and local apart by the year, from 1959.
- **Canada:** Statistics Canada, by the quarter: table 10-10-0015 from 1990, 36-10-0477 from 1961 before it.
- **United Kingdom:** the Office for National Statistics, by the quarter: from 1946, local government from 1997.
- **Germany, France and the other European nations, and the European Union:** Eurostat, from 1995 (Finland 1975, Iceland 1998), by the quarter where it has one, else by the year. Denmark's figures after 2023 are the IMF's, scaled to Eurostat's, and are by the year.
- **Japan, South Korea, Australia, Mexico:** the OECD's annual government accounts. Japan's before 2005 are the IMF's, and so are South Korea's central government's, with its social security funds, which its debt and interest include.
- **New Zealand, South Africa, China, Brazil, India:** the IMF, by the year, Brazil's by the quarter.

Each curve starts where both its debt, or interest, and its government's revenue are known. The twelve-month sums, and the two levels together outside the U.S., are worked out from the published figures. They are refreshed once a day.

A yearly revenue is spread over its year with [Daily values](?help=daily), and [carried on](?help=projections) past its last figure at its recent pace, as GDP is; the line of a debt stays solid there, the debt itself being known. A curve whose revenue stopped long ago ends within a year of it, and the message log says so: India's states' revenue is known to 2018, and its central government's to 2019 (one later figure, for the year to March 2023, leaves out the states' share of the taxes, which the earlier ones hold).

## On the command line

`--own-revenue` or `--own`; `--no-own` turns it off. It can't be combined with % of GDP (`-r`), [Per capita](?help=per-capita) (`-p`) or [Inflation adjusted](?help=constant-prices) (`--constant`): ticking one unticks the other. [Top and Bottom](?help=limits) are percentages (`--top:500%`). Without debt or interest ticked it has no effect, and its box is greyed.

On the tab [Compare](?help=compare) it has a box of its own (`--compare-own-revenue`), for debt, debt at market value and interest.
