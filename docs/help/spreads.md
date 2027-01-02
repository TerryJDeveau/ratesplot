# Yield spreads

The difference between two of a nation's bond yields, the first less the second, in percentage points, drawn as thick lines on the left axis. Where a spread is below zero, the shorter term yielding more than the longer (an inverted curve), the stretch between it and zero is shaded. Yield spreads draws them; Spreads chooses the pairs: by default 10y–2y wherever a nation has both terms, Spain 10y–3y, Mexico 10y–1y (its 2-year begins in 2022), South Africa and New Zealand 10y–3m (they have no other pair), Hungary 10y–3m and Romania 10y–3y (neither has a 2-year), Italy, the Netherlands, Finland, Ireland, Denmark, Norway, South Korea, Poland, Czechia and the European Union none (one term each), nor Iceland (an ordinary yield and a real one). 10y–3m, which forecasts recessions better in the research (the New York Fed's model uses it), is a box away. For the euro area's nations the spread most watched is the 10-year over Germany's, which [the comparison chart](?help=compare) draws with Germany as the base nation. Each nation's panel has a box for each of these and for 30y–10y, 2y–3m, 5y–2y, 30y–2y, 20y–10y and 20y–5y that its terms allow, and the command line takes any pair of the terms in [Bond yields](?help=yields), as `--spreads:7-1m`, the real ones too: `--spreads:10y-r10` is a nominal yield less the real one. The colours go to the spreads drawn, in the order given. On [the Compare tab](?help=compare) a spread is a measure of its own: one pair at a time, each nation's in the nation's colour, with a line at 0 in place of the shading.

Each spread is taken from the yields as the chart has them: the same sources and dates, a value wherever both terms have one. Where either term has a gap, the spread breaks with it, as [the yields](?help=yields) do: a break wherever either has gone ten days or more without a figure, but for the straight line that joins a late source's last day to the quote of the moment, which gives no figure for the days it crosses. So a spread is a monthly step where either of its yields is monthly, and with [the latest values](?help=latest-values) it runs on to the day's quotes. A pair with a term a nation doesn't have is named in the log and left off its chart. A spread is of two market yields, nominal or real: a yield less the inflation target (t5 to t30) or less later inflation (i5 to i30) is refused, since against its nominal term it would be the target, or that inflation, itself. An end label gives a spread in basis points, hundredths of a percentage point: "+47 pts" is 0.47 points.

## Canada

10y–2y ticked at the start; 10y–3m, 30y–10y, 2y–3m, 5y–2y, 30y–2y and 10y–5y offered, Canada having no 20-year. The Bank of Canada's yields: monthly steps from 1951 (2y–3m and 30y–2y from 1949), daily from 2001.

Before 2001 the 2-year is the 1 to 3 year average until 1982-05, the 5-year the 3 to 5 year average until 1980-10, the 10-year the 5 to 10 year average and the 30-year the over-10-year average, so the spreads of those years are between those averages; from 2001 the 30-year is the long-term benchmark.

## The United States

10y–2y ticked at the start; 10y–3m, 30y–10y, 2y–3m, 5y–2y, 30y–2y, 10y–5y, 20y–10y and 20y–5y offered. The Treasury's constant-maturity yields, daily: 10y–2y from 1976-06, 30y–10y from 1977-02, 10y–3m from 1981-09. The pairs with the 20-year break from 1987-01 to 1993-09, where it has no figures.

The program's 10y–2y and 10y–3m agree with FRED's own spread series ([T10Y2Y](https://fred.stlouisfed.org/series/T10Y2Y), [T10Y3M](https://fred.stlouisfed.org/series/T10Y3M)) on every day but five, all in the 1990s, on which FRED's spread is not the difference of the yields it publishes; the program's source checks compare them again.

## The United Kingdom

10y–2y ticked at the start (10y–5y before version 14.13, which brought the 2-year); 10y–3m, 30y–10y, 2y–3m, 5y–2y, 30y–2y, 10y–5y, 20y–10y and 20y–5y offered. The yields the program works out from the Bank of England's curve, and the Bank's monthly averages before them ([Bond yields](?help=yields)): 10y–2y, 10y–5y and 5y–2y daily from 1979-01-02, 20y–10y from 1963, 20y–5y from 1979, 30y–10y and 30y–2y daily from 2016-01-04, 10y–3m from 1975-01 and 2y–3m from 1979-01.

Where one of the two is known by the month alone, the spread is a step a month: the 10-year before 1979, the 20-year before 1992-02 and the 3-month before 2009. The other term is then taken for the same month: its average where the monthly figure is an average (the 10- and 20-year's), its last day's where that is a month's end (the 3-month's bills). Before 1979, 10y–3m is the 10-year's average of the month less the bills' yield at its end. From 1979 to 1992-01, 20y–10y is the published average of the 20-year less the curve's average of the 10-year, two sources: over the 74 of those months for which the curve has both, it stands 0.16 points higher than the curve's own difference on average. A spread with the 3-month is drawn from the month's last day, the day of the bills' yield; the others from its first.

⚠ From 2009 the 3-month is the rate of overnight index swaps, no bill's yield, so 10y–3m and 2y–3m are a gilt's yield less a swap's rate.

## Germany

10y–2y ticked at the start; 30y–10y, 5y–2y, 30y–2y, 10y–5y, 20y–10y and 20y–5y offered (no 3-month, so no 10y–3m or 2y–3m). The Bundesbank's yields: month-end steps from 1972-09, daily from 1997-08; the pairs with the 20-year from 1986-06, those with the 30-year from 2000-01, daily from 2000-08.

## France

10y–2y ticked at the start; 30y–10y, 5y–2y, 30y–2y, 10y–5y, 20y–10y and 20y–5y offered (no 3-month). The Banque de France's yields, daily: any two of its terms from 2004-11, the pairs with the 30-year from 2006-10. Before 2004-11 the 10-year is a monthly average and no other term exists, so no spread is drawn there.

## Portugal

10y–2y ticked at the start; 5y–2y and 10y–5y offered. The Banco de Portugal's yields, daily, from 1993-07 (the 5-year's pairs from 1994-02), each broken where either of its terms has a gap: the 2-year's pairs where it misses several months a year to 1998, and 2002-07 to 2003-02; the 5-year's where it misses some months a year to 1997. In 2011 and early 2012 the 2-year yielded up to 8 points more than the 10-year.

## Spain

10y–3y ticked at the start, Spain having no 2-year; 10y–5y and 5y–3y offered. The Banco de España's yields, daily: 5y–3y from 1988-09; 10y–3y and 10y–5y daily from 1991-11, and before it, where the 10-year is a monthly average, monthly steps, each the month's average less the shorter term's figure on its first day. Each is broken where either of its terms has a gap: 5y–3y a dozen times before 1996 (the 5-year's 1990-02-13 to 1990-08-23 the longest), 10y–3y where the 3-year misses 1995-01-25 to 1995-02-23.

## Italy, the Netherlands, Finland, Ireland, Denmark and Norway

None of their own: each has the 10-year alone, so there is no pair. The spread watched for them is the 10-year over Germany's, which [the comparison chart](?help=compare) draws with Germany as the base nation.

## Japan

10y–2y ticked at the start; 30y–10y, 5y–2y, 30y–2y, 10y–5y, 20y–10y and 20y–5y offered (no 3-month). The Ministry of Finance's yields, daily: 5y–2y from 1974-09-24, 10y–2y and 10y–5y from 1986-07-05, 20y–10y and 20y–5y from 1986-12-01, 30y–10y and 30y–2y from 1999-09-02.

So 5y–2y is the one pair drawn before 1986, and it breaks from 1978-05 to 1979-08, where the 2-year has no figures. Every pair breaks over the holidays of 2019-04-27 to 2019-05-06, ten days with no figure, as the yields do. There are no quotes during the day for Japan: each spread ends at the Ministry's last day, the day before.

## Australia

10y–2y ticked at the start; 5y–2y and 10y–5y offered (no 3-month or 30-year). The Reserve Bank's yields: 10y–5y from 1972-01 (month-end before 1995), 10y–2y and 5y–2y from 1995-01-03, daily.

The pairs with the 2- or 5-year break from 2013-05-20 to 2013-08-30, where those terms have no figure. There are no quotes during the day for Australia: each spread ends at the Bank's last day published.

## South Korea

None of its own: it has the 10-year alone, so there is no pair. Its 10-year over another nation's is drawn by [the comparison chart](?help=compare) with that nation as the base nation.

## India

10y–2y ticked at the start, from 1996-05; every pair of its terms offered, 1 to 30 years, monthly. Between two of the Reserve Bank's month-end yields the spread is exact; with the 10-year, from 2005 a month's average ([Bond yields](?help=yields)), it is good to about 0.1 point (0.10 on average, 0.64 at most, 2016-12, against the month-end 10-year, 2013-04 to 2026-06).

Each breaks where either term has no figure: every one in 2005-04 to 2008-03 and 2011-07 to 2013-03. It ends with the last Handbook's month, 2026-06.

## China

10y–2y ticked at the start; 10y–3m, 30y–10y, 2y–3m, 5y–2y, 30y–2y and 10y–5y offered (no 20-year). The Ministry of Finance's yields, daily from 2006-03-01, every term on every day: 10y–2y at 0.42 points on 2026-12-24, 0.61 on average.

10y–2y was below zero on ten days, in June 2013 and in May and June 2017, by 0.05 at most; 10y–3m by 1.51 on 2013-06-21, when money ran short. Every pair breaks from 2020-01-23 to 2020-02-03, a holiday of eleven days, as the yields do. There are no quotes during the day for China: each spread ends at the last day the program holds.

## Mexico

10y–1y ticked at the start, since the 2-year begins only in 2022-10; 10y–2y, 10y–3m, 30y–10y, 2y–3m, 5y–2y, 30y–2y, 10y–5y, 20y–10y and 20y–5y offered. The yields worked out from Banco de México's prices, daily from 2003-05-16, less the bills' as published: 10y–1y at 2.24 points on 2026-12-23. Before 2003-05-16 both are the auctions' monthly means, so the spread is a step a month, from 2001-07, broken where either had none.

10y–1y was highest at 3.26 points on 2009-07-15 and lowest at -3.07 on 2023-04-11. The bills' yields are simple and the bonds' compounded every 182 days, as each is quoted. There are no quotes during the day for Mexico.

## South Africa

10y–3m ticked at the start, the one pair its two terms make: the OECD's 10-year less the IMF's 91-day Treasury bill, a step a month from 1957-01, broken at 1987-09, where the bill has no figure. 1.84 points in 2026-10, 6.97 at its highest (1987-06), -5.75 at its lowest (1984-08); it was last below zero from 2006-11 to 2009-03. The bill's is a yield on 91 days and the 10-year's on bonds of 10 years and over, later 10 to 15 ([Bond yields](?help=yields)).

## Brazil

10y–2y ticked at the start; 5y–2y and 10y–5y offered. The yields of its Treasury's bonds, daily: 10y–2y and 10y–5y from 2007-01-17, 5y–2y from 2005-07-26. 10y–2y stood at 0.44 points on 2026-12-23. There is no 10y–3m, since Brazil has no 3-month yield; 10y–1y can be typed on the command line, `--br:spreads:10y-1y`.

10y–2y was highest at 4.85 points on 2020-05-13 and lowest at -1.50 on 2015-06-29; it was last below zero on 2026-10-28. It breaks from 2021-07-05 to 11-24, where no bond was near enough to 2 years. 10y–r10, the inflation the market allows for, was 6.60 points on 2026-12-23. A step of a tenth of a point or more can be a new bond taking the place of the old one at either term ([Bond yields](?help=yields)). There are no quotes during the day for Brazil.

## Switzerland

10y–2y ticked at the start; 30y–10y, 5y–2y, 30y–2y, 10y–5y, 20y–10y and 20y–5y offered. The Swiss National Bank's daily yields from 1988-01-04, those with the 30-year from 1997-12-29. 10y–2y stood at 0.21 points on 2026-11-30. ⚠ A spread ends with the last month: only the 10-year is published by the day in between ([Bond yields](?help=yields)). There is no 10y–3m, since Switzerland has no daily 3-month yield.

10y–2y was highest at 2.37 points on 1996-01-29 and lowest at -1.79 on 1990-01-22; it was below zero from the end of 1988 to the beginning of 1993, and again for much of 2023 and 2024. There are no quotes during the day for Switzerland.

## Sweden

10y–2y ticked at the start; 10y–3m, 2y–3m, 5y–2y and 10y–5y offered. The Riksbank's daily yields from January 1987. 10y–2y stood at 0.32 points on 2026-12-23, 10y–3m at 0.67.

10y–2y was highest at 2.85 points on 2009-12-04 and lowest at -2.98 on 1992-09-09; it was below zero from the end of 1988 to the end of 1992, for some months of 2008, and from the summer of 2022 to the autumn of 2024. ⚠ 10y–3m fell to -23.3 points on 1992-09-16, when the 3-month bill stood at 35% ([Sweden](?help=sweden)).

## New Zealand

10y–3m ticked at the start, the one pair its two terms make: the OECD's 10-year less the IMF's Treasury bill, a step a month from 1978-01, broken where either has no figure. 1.73 points in 2026-11, 7.51 at its highest (1984-09), -8.95 at its lowest (1987-02). It was below zero in nearly every month it has from 1985-06 to 1991-06, and from 1994-12 to 1996-12, 1997-07 to 1998-08, 2004-09 to 2008-09 and 2022-11 to 2024-10.

## Iceland

None offered. Its two terms are the 5-year and the index-linked 10-year, an ordinary yield and a real one, whose difference is not a slope of the yield curve but, roughly, the inflation the market allowed for; typed, `--is:sp:5-r10`, it is drawn to 2022-08.

## Poland and Czechia

None: Eurostat's 10-year yield is the only one either has, and a spread takes two.

## Hungary

10y–3m ticked at the start, there being no 2-year; 10y–5y, 20y–10y and 20y–5y offered, the last two from 2020-05-20. The ÁKK's daily yields from 2002-01-03, and before them a step a month, from the yields at each month's end, from 1999-01. 10y–3m stood at 0.95 points on 2026-12-23.

10y–3m was highest at 3.90 points on 2018-10-10 and lowest at -6.85 on 2023-01-26. By its monthly averages it was below zero from its first month, 1999-01, to 2003-01, in most months from 2003-05 to 2009-01, from 2022-08 to 2024-03, and from 2026-05 to 2026-07.

## Romania

10y–3y ticked at the start, there being no 2-year; 10y–5y offered. Both daily from 2011-01-10, the difference of two midpoints the program works out of the fixing of the National Bank of Romania and LSEG ([Bond yields](?help=yields)). 10y–3y stood at 0.275 points on 2026-12-24.

10y–3y was highest at 2.605 points on 2017-07-07 and lowest at -0.47 on 2025-05-13. It has been below zero on 65 days, all of them in 2022 and 2025, the most in 2025-10 (17).

## The European Union

None: its 10-year yield is the only one, and a spread takes two.

## How the program keeps these figures

Each source's figures are kept in the program as the source published them. A job on GitHub asks every live source each day and adds the new figures; a revision of older ones waits for review before it is taken. When a chart is drawn, the program takes only the newest figures from each source and draws the older ones from what it holds: those from 24 months before the last figure it holds where the source revises its figures (GDP, debt, interest, population and the mortgage rates from surveys), from two months before where it doesn't (the yields, and the rates that are set or traded). If a source doesn't answer, the chart is drawn from what the program holds, with a warning naming the source and its last date. Statistics Canada is checked once a day: on a day it doesn't answer, it is asked nothing more until the next day in Ottawa, and where another source publishes the same figures (the consumer price index at the Bank of Canada, GDP in the IMF's copy at FRED, interest, consolidated and federal, at the IMF itself), that source's newer figures follow Statistics Canada's last, and the warning names them. The sources that have stopped (Statistics Canada's old tables, Historical Statistics of Canada, the Bank of Canada's historical tables, the Bank of England's dataset, and the series the Federal Reserve, the Bundesbank and the ECB no longer update) are kept as they were last published, and asked nothing.
