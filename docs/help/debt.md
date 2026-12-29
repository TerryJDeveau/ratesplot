# Aggregate public debt

The debt of each nation's governments at each date, on the right axis, in its own currency (as a share of GDP under [As % of GDP](?help=percent-of-gdp), of its government's revenue under [As % of own revenue](?help=own-revenue), per person under [Per capita](?help=per-capita)). Debt is a stock: each figure is the level on the last day of its month, quarter or year, and the line holds it until the next figure, as a step. A figure is carried at most a year past the last one, so the line stops where a source stops. With levels of government ticked, each level is drawn instead of the total: [Debt and interest by level](?help=levels).

The four nations' figures aren't one measure. Canada's, the UK's and Germany's are general government gross debt as their national accounts define it, with what one government owes another netted out (in Canada's, for debt securities only). The U.S. line adds the federal government's total public debt to state and local debt, with nothing netted out. The older figures before them are narrower measures, bonds and bills alone or one government's debt alone; each nation's section below says which.

Seventeen nations' panels offer the debt twice under Aggregate debts: Face value, ticked at the start, the amount to be repaid, and Market value, what the bonds would sell for on the day. Loans and deposits have no price and count at their amount in both. Market value is under face value where the bonds pay less than the day's yields, over it where they pay more. It is carried on to today, with the [projections](?help=projections), as every debt is, at its pace over the year before, so not by the day's yields. How far the two lie apart can be compared between nations: [Compare the nations](?help=compare).

## Canada

Face value, ticked at the start, is general government's gross debt, as below. Market value is Statistics Canada's own, from the same table: the debt with its debt securities, 70 % of it, at the day's prices, so it falls when yields rise; the loans, deposits, pensions and accounts payable in it are the same as at face value. Ticked together, both are drawn. The levels of government are at face value alone, and the comparison draws either.

- **1867 to 1932: federal debt alone.** Historical Statistics of Canada, second edition, series H37 and H38: the federal government's bonded debt less its sinking funds, and its treasury bills, at each fiscal year's end ([section H](https://www150.statcan.gc.ca/n1/pub/11-516-x/sectionh/4057752-eng.htm)). No provincial or local figures exist before 1933, and federal debt was about half the total then, so it is drawn as a curve of its own, dotted, "Federal CDN Public Debt (pre-1933)", and not joined to the total.
- **1933 to 1960: all governments.** The same source: federal H37 and H38, provincial H384 and H385 (net funded debt and treasury bills) and local H400 (net funded debt), added together, for 1933, 1937, 1939, 1941 and 1943, then each year from 1945.
- **1961 to 1989: the national balance sheets.** Statistics Canada's tables [36-10-0533](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610053301) (federal government) and [36-10-0534](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610053401) (provincial and local governments), annual, 1961 to 2011, no longer updated: the short-term paper and bonds the governments owe, at book value, at each year's end. The tables list short-term paper and bonds twice, once among the governments' assets and once among their liabilities; the program reads the liabilities.
- **1990 on: general government gross debt.** Statistics Canada's table [36-10-0467](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610046701), quarterly, its line "Debt": besides bonds and bills it counts loans, pension liabilities and accounts payable. The table notes that it is consolidated for debt securities only. Published about ten weeks after each quarter: the release of 2026-09-11 brought the second quarter of 2026.
- **Market value, when ticked under Aggregate debts, from 1990-Q1.** The same table's "Debt" with its line "Financial liabilities, securities other than shares, market value" in the place of the one without "market value", the one that is counted in it: C$3,995.2 billion in 2026-Q3, 5.3 % under the face value. It was 9.9 % over it at the most (2015-Q1) and 7.0 % under at the least (2023-Q3). The program does the sum; the table doesn't give it.

Where two sources overlap, the newer one is drawn and the older one is scaled to meet it: by the median ratio of the two over the years both cover (to 1994), reached year by year over the older one's last five years, so that the line has no jump at the join. Historical Statistics' figures for 1956 to 1960 are scaled up by as much as 5.1 % to meet the balance sheets, and the balance sheets' for 1985 to 1989 by as much as 27 % to meet table 36-10-0467, whose debt counts more kinds of liability.

## The United States

Face value, ticked at the start, is the federal, state and local governments' debt at the amount to be repaid. Market value has the federal debt at the day's prices, as the Federal Reserve Bank of Dallas works it out, so it falls when yields rise; the states' and local governments', 8.5 % of the whole, stays at face value, no market value of it being published, and the legend says so. Ticked together, both are drawn. The levels of government are at face value alone, and the comparison draws either.

- **Federal: total public debt.** The U.S. Treasury's quarterly figure, [GFDEBTN on FRED](https://fred.stlouisfed.org/series/GFDEBTN), millions of dollars at each quarter's end, from 1966; FRED had the second quarter of 2026 on 2026-10-01. It includes the intragovernmental holdings: the debt the Treasury owes the government's own trust funds, Social Security's among them, as well as the debt held by the public ([the Treasury's definition](https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/)).
- **State and local: debt securities and loans.** The Federal Reserve's Financial Accounts of the United States (Z.1), [SLGSDODNS on FRED](https://fred.stlouisfed.org/series/SLGSDODNS), millions of dollars at each quarter's end, from 1945; published about ten weeks after each quarter (the next on 2026-12-10). FRED notes that each release may revise the series.

- **Market value, when ticked under Aggregate debts, from the end of 1945.** The Dallas Fed's market value of gross federal debt, [MVGFD027MNFRBDAL](https://fred.stlouisfed.org/series/MVGFD027MNFRBDAL), billions of dollars, monthly from 1942, each figure the last business day's ([its page](https://www.dallasfed.org/research/econdata/govdebt)), taken at each quarter's end, plus the state and local debt above as it is: $40,773.5 billion in 2026-Q3, 7.1 % under the face value; 10.1 % over it at the most (2020-Q1), 8.5 % under at the least (2023-Q3). ⚠ About a quarter to a half of the federal debt, that which can't be sold, has no price: the Dallas Fed values it at the price of the part that can. To 1951 the state and local debt has one figure a year, so the line has too.

The line at face value is the sum of the two, from 1966, where the federal series begins. With Intraday quotes on end date ticked (`--cur`), federal debt is carried on from its last quarter to the chart's end by the Treasury's daily Debt to the Penny.

## The United Kingdom

Face value, ticked at the start, is general government's gross debt at the amount to be repaid. Net is the public sector's debt less its liquid assets, the UK's headline measure. Market value is the gross debt with its gilts at the day's prices, worked out by the Bank for International Settlements (BIS), so it falls when yields rise. Those ticked are drawn together. The levels of government are at face value alone, and the comparison draws the gross debt at either value.

- **Gross debt, from March 1975.** General government consolidated gross debt, the Maastricht measure, [BKPX at the ONS](https://www.ons.gov.uk/economy/governmentpublicsectorandtaxes/publicsectorfinance/timeseries/bkpx/pusf), millions of pounds at each month's end, from the public sector finances. Published about three weeks after each month: the release of 2026-10-21 brought September 2026; the next is 2026-11-20.
- **Before 1975: the national debt.** Central government's debt at the end of each financial year (31 March), from 1691, in the Bank of England's dataset "A millennium of macroeconomic data", version 3.1 ([research datasets](https://www.bankofengland.co.uk/statistics/research-datasets)). It is a different quantity from gross debt, so it is drawn as a curve of its own, dotted, "UK National Debt (pre-1975)", until gross debt begins. The two are within 3 % where they meet: £52.1 billion and £53.7 billion on 1975-03-31.
- **Net debt, when ticked under Aggregate debts.** Public sector net debt excluding the public sector banks, the UK's headline measure, [HF6W at the ONS](https://www.ons.gov.uk/economy/governmentpublicsectorandtaxes/publicsectorfinance/timeseries/hf6w/pusf), billions of pounds at each month's end, from March 1975, published with gross debt. It covers the whole public sector, not only general government: what it owes the UK private sector and overseas, less its liquid assets. Of the four nations only the UK has it; gross debt alone is drawn by default.
- **Market value, when ticked under Aggregate debts.** The BIS's total credit to general government, [QGBGAMXDCA](https://fred.stlouisfed.org/series/QGBGAMXDCA) on FRED, billions of pounds: at each quarter's end from 1997-Q1, and each March from 1987 to 1996. £2,712.4 billion in 2026-Q2, 14.8 % under the face value; 37.0 % over it at the most (2020-Q2), 15.1 % under at the least (2025-Q3). ⚠ The BIS's series begins in 1966, but to 1986, and in every quarter but the first of each year from 1987 to 1996, it repeats the face value, so those quarters are left out.

## Germany

Face value, ticked at the start, is general government's gross debt at the amount to be repaid. Market value is the same debt with its bonds at the day's prices, worked out by the Bank for International Settlements (BIS), so it falls when yields rise. Ticked together, both are drawn. The levels of government are at face value alone, and the comparison draws either.

- **1950 to 1990: West Germany's.** The public budgets' debt to the non-public sector, from the Federal Statistical Office's [Fachserie 14 Reihe 5, 2021](https://www.destatis.de/DE/Themen/Staat/Oeffentliche-Finanzen/Schulden-Finanzvermoegen/Publikationen/Downloads-Schulden/schulden-oeffentlicher-haushalte-2140500217005.xlsx?__blob=publicationFile), sheet 1.1.1, in millions of euros: at 31 March of each year to 1959, then at 31 December from 1960, so there is no figure between 1959-03 and 1960-12. West Berlin is in from 1952 and the Saarland from 1960, each left as a step in the line.
- **The join at 1991.** The same table gives all of Germany at the end of 1991 as 599.51 billion euros, where the ECB's Maastricht measure has 618.22 billion: over one territory, the two measures differ by 3.1 %. So the older figures rise to the ECB's level by a ramp: 1986 as published, then in equal steps of the logarithm to 3.12 % at 1990, whose 538.33 billion is drawn as 555.13. The rise from 1990 to 1991, 11.4 %, is then the table's own, unification included; between the figures as published it would be 14.8 %.
- **1991 to 1999: year ends.** General government consolidated debt, annual, from the ECB's government finance statistics ([the series on the ECB Data Portal](https://data.ecb.europa.eu/data/datasets/GFS/GFS.A.N.DE.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T)), at each year's end from 1991.
- **2000 on: quarters.** General government consolidated gross debt, the Maastricht measure, Eurostat's dataset [gov_10q_ggdebt](https://ec.europa.eu/eurostat/databrowser/view/gov_10q_ggdebt/default/table?lang=en), millions of euros at each quarter's end. The nations send it to Eurostat within three months of each quarter's end ([Eurostat's notes](https://ec.europa.eu/eurostat/cache/metadata/en/gov_10q_ggdebt_esms.htm)); the second quarter of 2026 is the latest. The ECB's year ends equal Eurostat's fourth quarters where both exist, so no scaling is needed.
- **Market value, when ticked under Aggregate debts, from 1998-Q4.** The BIS's total credit to general government, [QDEGAMXDCA](https://fred.stlouisfed.org/series/QDEGAMXDCA) on FRED, billions of euros at each quarter's end: €2,726.2 billion in 2026-Q2, 6.8 % under the face value; 13.6 % over it at the most (2020-Q2), 8.7 % under at the least (2023-Q3).

Figures before 1999 are Deutsche Marks converted to euros at 1.95583, as the ECB and Eurostat publish them.

As a [percent of GDP](?help=percent-of-gdp), the line begins at 1951-03-31, the first debt with a year's GDP before it. To 1959 the GDP leaves out West Berlin and the Saarland, while the debt has West Berlin from 1952, so those years mix territories; the GDP's step for the two at the end of 1960 is 6.0 %.

## France, Portugal, Italy, Spain, the Netherlands, Finland, Ireland, Denmark and Norway

Face value, ticked at the start, is general government's gross debt at the amount to be repaid. Market value is the same debt with its bonds at the day's prices, worked out by the Bank for International Settlements (BIS), so it falls when yields rise. Ticked together, both are drawn. The levels of government are at face value alone, and the comparison draws either.

Where the figures at face value come from is on each nation's page: [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark) and [Norway](?help=norway). The market value is the BIS's total credit to general government on FRED, billions at each quarter's end. In 2026-Q2, and against the face value drawn then and at its most and least:

- **France**, [QFRGAMXDCA](https://fred.stlouisfed.org/series/QFRGAMXDCA), from 1998-Q4: €3,356.3 billion, 6.7 % under; 17.4 % over (2016-Q3), 7.6 % under (2023-Q3).
- **Portugal**, [QPTGAMXDCA](https://fred.stlouisfed.org/series/QPTGAMXDCA), from 1995-Q1: €288.4 billion, 1.8 % under; 12.7 % over (2019-Q3), 15.5 % under (2011-Q4).
- **Italy**, [QITGAMXDCA](https://fred.stlouisfed.org/series/QITGAMXDCA), from 1995-Q1: €3,209.6 billion, the same to a tenth of a percent; 14.4 % over (2015-Q1), 6.4 % under (1995-Q4).
- **Spain**, [QESGAMXDCA](https://fred.stlouisfed.org/series/QESGAMXDCA), from 1995-Q1: €1,725.6 billion, 2.1 % under; 17.6 % over (2019-Q3), 6.7 % under (2023-Q3).
- **The Netherlands**, [QNLGAMXDCA](https://fred.stlouisfed.org/series/QNLGAMXDCA), from 1998-Q4: €492.7 billion, 5.9 % under; 17.9 % over (2019-Q3), 8.0 % under (2023-Q3).
- **Finland**, [QFIGAMXDCA](https://fred.stlouisfed.org/series/QFIGAMXDCA), from 1998-Q4: €244.0 billion, 6.0 % under; 15.8 % over (1998-Q4), 9.8 % under (2023-Q3).
- **Ireland**, [QIEGAMXDCA](https://fred.stlouisfed.org/series/QIEGAMXDCA), from 1998-Q4: €190.8 billion, 7.3 % under; 17.7 % over (2015-Q1), 14.1 % under (2011-Q2).
- **Denmark**, [QDKGAMXDCA](https://fred.stlouisfed.org/series/QDKGAMXDCA), from 1995-Q1: DKr 810.4 billion, 5.5 % under; 21.8 % over (2019-Q3), 8.1 % under (2023-Q3).
- **Norway**, [QNOGAMXDCA](https://fred.stlouisfed.org/series/QNOGAMXDCA), from 1995-Q4, four years before the face value: NKr 3,403.1 billion, 0.7 % under; 4.2 % over (2014-Q4), 1.7 % under (2001-Q2).

## Japan

Face value, ticked at the start, is general government's loans and debt securities at the amount to be repaid, as the other nations' debt is, worked out by the Bank for International Settlements (BIS). Market value is the loans and debt securities of the Bank of Japan's flow of funds, the bonds at the day's prices, so it falls when yields rise. Ticked together, both are drawn. The levels of government are at market value alone, and the comparison draws either.

- **Face value, from 1997-Q4.** The BIS's nominal total credit to general government, [QJPGANXDCA on FRED](https://fred.stlouisfed.org/series/QJPGANXDCA), billions of yen at each quarter's end: ¥1,300.8 trillion in 2026-Q2, 192 % of GDP. The BIS nets out what one part of government owes another, for Japan only in part, and at face value in the proportion the market values give, so the figure is an estimate ([its documentation](https://www.bis.org/statistics/totcredit/credgov_doc.pdf), pages 5 and 6).
- **Face value, March 1980 to March 1997.** The BIS has none before 1997-Q4, so the flow of funds' figures at the end of each fiscal year (below) are drawn, brought to its level. At the end of 1997 face value was 0.887 of the flow of funds' figure; the March figures reach that ratio in equal steps of the logarithm, from March 1993, drawn as published, to March 1997, whose ¥471.6 trillion is drawn as ¥418.3 trillion. The rise from then to December 1997, 7.5 %, is the flow of funds' own.
- **Market value, when ticked under Aggregate debts.** General government's loans and debt securities (liabilities) in the Bank of Japan's flow of funds, each March from 1980 to 1997, then each quarter's end from 1997-Q4: ¥1,273.8 trillion in 2026-Q2. Nothing is netted out: a loan from one part of government to another is in the borrower's debt. So the two lines differ in what they count as well as in the bonds' prices: the BIS's own market value, netted, was ¥1,168.1 trillion in 2026-Q2.

## Australia

Face value, ticked at the start, is general government's loans and debt securities at the amount to be repaid, as the other nations' debt is, worked out by the Bank for International Settlements (BIS). Market value is the same debt in the financial accounts of the Australian Bureau of Statistics (ABS), the bonds at the day's prices, so it falls when yields rise. Ticked together, both are drawn. The levels of government are at market value alone, and the comparison draws either.

- **Face value, from 1988-Q2.** The BIS's nominal total credit to general government, [QAUGANXDCA on FRED](https://fred.stlouisfed.org/series/QAUGANXDCA), billions of Australian dollars at each quarter's end: A$1,514.5 billion in 2026-Q2, 52 % of GDP. The figure is known for each June alone: the BIS works out the quarters between, and may carry the newest on with the IMF's forecasts ([its documentation](https://www.bis.org/statistics/totcredit/credgov_doc.pdf), page 3).
- **Market value, when ticked under Aggregate debts.** General government's loans and debt securities in the ABS's financial accounts (5232.0, table 28), amounts outstanding at each quarter's end from 1988-Q2: A$1,477.1 billion in 2026-Q2. Face value was 0.91 of it at the end of 2020, when yields were near their lowest, and 1.03 of it in 2026-Q2.

## South Korea

Market value alone: general government's loans and debt securities, the bonds at the day's prices, worked out by the Bank for International Settlements (BIS) from the Bank of Korea's flow of funds, so it falls when yields rise. The BIS has no figure at face value for South Korea ([its documentation](https://www.bis.org/statistics/totcredit/credgov_doc.pdf), page 6), as it has for Japan and Australia, so there is nothing to choose under Aggregate debts, and beside other nations' its debt is not quite the same measure. Against the debt securities and loans in the IMF's yearly balance sheets it stood between 0.91 of them (2022, when yields had risen) and 1.04.

- **From 1990-Q4.** The BIS's total credit to general government, [QKRGAMXDCA on FRED](https://fred.stlouisfed.org/series/QKRGAMXDCA), billions of won at each quarter's end: ₩1,252.6 trillion in 2026-Q2, 42 % of GDP.
- **1990 to 2002: straight lines between year ends.** Each year's four quarters change by the same amount, so only the year ends are figures, and they are 0.56 to 0.57 of the general government debt the IMF gives for the same years.
- **2003 to 2010: part of the rise is a change in what is counted.** Over those years the line climbs from 0.59 to 0.93 of the IMF's figure, where it has stayed since (0.83 to 0.93). Drawn as published, so a growth rate taken across those years is too high.

## India

Face value: the liabilities of the central and state governments together, less what the two owe each other, worked out by the Bank for International Settlements (BIS) from the Reserve Bank of India's statistics. They take in the small savings, provident and reserve funds the governments hold as well as their bonds and loans. The BIS gives no market value for India, so there is nothing to choose under Aggregate debts.

- **From 1981-Q1.** The BIS's nominal total credit to general government, [QINGANXDCA on FRED](https://fred.stlouisfed.org/series/QINGANXDCA), billions of rupees at each quarter's end: ₹295.5 trillion in 2026-Q2, 84 % of GDP.
- **Measured once a year, at 31 March.** India's accounts close with its fiscal year, and the BIS puts the quarters between on a straight line: each fiscal year's four changes are equal in all 45 from 1981-82 to 2025-26 (measured 2026-12-24). So the line bends each spring alone, its trailing twelve-month change ([General options](?help=general-options)) moves in straight runs, and the quarters after the last 31 March are an estimate.
- **As % of GDP,** the figures before 2022 stand up to 3.9 % of themselves above those published at the time, the past GDP having been scaled down to the new base year ([India](?help=india)).

## China

Official, ticked at the start: what the central government and the local governments owe by law, counted by China's Ministry of Finance. IMF estimate: the IMF staff's figure of what general government owes, which takes in part of the debt of the companies local governments borrow through. Ticked together, both are drawn; the comparison draws the official debt. The two are never joined: at the end of 2025 the estimate stood CN¥42.2 trillion, or 44 %, above the official debt, and between 39 and 58 % above it at the ends of the years before.

- **Official, from the end of 2016.** The sum of two figures at each quarter's end that has both: at the end of 2016 and of 2017, each June and December to 2019-06, then each quarter. CN¥102.7 trillion in 2026-Q2, 71 % of GDP; it was CN¥27.4 trillion at the end of 2016.
- **Its central part** is the World Bank's [Quarterly Public Sector Debt](https://www.worldbank.org/en/programs/debt-statistics/qpsd) (gross debt of central government at nominal value, series DP.DOD.DECT.CR.CG), bonds and loans at home and abroad. Two quarters the World Bank lacks are the ministry's own, typed in: the end of 2022, from the China Statistical Yearbook 2025 (table 7-7), and 2026-Q2, from its "Central Government Operations and Debt". A newer quarter waits for the World Bank's, some seven and a half months after it ends.
- **Its local part** is the balance of general and special debt in [the ministry's monthly release](https://zwgls.mof.gov.cn/tjsj/) of each quarter's last month; the end of 2016 is from the final accounts of 2017. The releases of a year's end come before its final accounts, which for 2017 were 0.24 % higher. The ends of 2024-Q1 and 2026-Q1 are lacking so far, the ministry's pages having failed to open on 2026-12-24; the line goes from the quarter before to the quarter after.
- **What it leaves out.** The financing vehicles' debt, which the governments don't count as their own. The State Council's [report to the legislature on 2025](http://www.npc.gov.cn/npc/c2/c30834/202608/t20260831_457292.html) names CN¥6.5 trillion of "hidden" local debt beside the CN¥41.2 trillion of central and CN¥54.8 trillion of local debt that this line holds at the end of that year.
- **IMF estimate, from the end of 1995.** The BIS's nominal total credit to general government, [QCNGANXDCA on FRED](https://fred.stlouisfed.org/series/QCNGANXDCA), billions of yuan: CN¥146.3 trillion in 2026-Q2, 102 % of GDP. ⚠ It is a yearly estimate, the one in the IMF's World Economic Outlook: the BIS draws the quarters between two year ends on a straight line ([its documentation](https://www.bis.org/statistics/totcredit/credgov_doc.pdf), page 4), and those after the last lead to the IMF's forecast. The IMF says it "includes 2/3 of LGFV debt", the vehicles' ([its staff report on China of 2026](https://www.imf.org/-/media/files/publications/cr/2026/english/1chnea2026001-source-pdf.pdf)); less the official debt, it comes to 56 to 60 % of theirs. In 2016 it rises by CN¥9.3 trillion, or 32 %, much of it a change in what is counted, so a growth rate taken across that year is too high.

## Mexico

General government, ticked at the start: what the federal government, the states and the municipalities owe. Public sector: that, and what the state's companies and banks owe, Pemex and the electricity company (CFE) above all. Ticked together, both are drawn; the comparison draws general government's. The two are never joined: the public sector's was 1.12 times general government's in 2026-Q2, 1.32 at most (2016-Q3).

- **General government, from 2008-Q1.** The World Bank's [Quarterly Public Sector Debt](https://www.worldbank.org/en/programs/debt-statistics/qpsd) (gross debt at nominal value, series DP.DOD.DECT.CR.GG), at each quarter's end: MX$18.8 trillion in 2026-Q2, 51 % of GDP; MX$2.6 trillion, 21 %, when it begins. It rises by 17.6 % in 2008-Q4, MX$271 billion of that the reform of the public servants' pensions (ISSSTE). A quarter comes out some four and a half months after it ends.
- **⚠ Before 2008: the federal government's alone**, from 1990-Q4, a curve of its own, dotted, "Mexican Federal Debt (pre-2008)", not scaled: the Bank for International Settlements', [QMXGANXDCA on FRED](https://fred.stlouisfed.org/series/QMXGANXDCA). FRED's title calls it general government's; the BIS's [notes](https://www.bis.org/statistics/totcredit/credgov_doc.pdf) say that Mexico's is central government's, and it equals the World Bank's central government in all 74 quarters both have. In 2008-Q1 it was 7 % below general government's. From 1991 to 2005 its quarters lie on straight lines between year ends.
- **Public sector, from 2008-Q1.** The same database's series DP.DOD.DECT.CR.PS, gross: MX$21.0 trillion in 2026-Q2, 57 % of GDP. Of the MX$2.2 trillion it adds, 1.6 are the public companies' and 0.6 other bodies', by their size the development banks, which the World Bank doesn't name. The companies' part went from MX$0.15 trillion at the end of 2008 to 0.68 a year later: Banco de México's own net measure has MX$0.9 trillion of Pemex's project financing (Pidiregas) come in in January 2009.
- **Two other figures, not drawn.** The IMF's "general government gross debt" of Mexico, 60.6 % of GDP in 2025, takes in the state's companies and development banks and leaves the states and municipalities out, by its own note. The finance ministry's headline, the balance of the public sector's borrowing requirements (SHRFSP), is another measure again; its site didn't answer on 2026-12-24, so it isn't compared here.

## South Africa

National government, ticked at the start: what the national government owes. General government: every level of government's, and every kind of liability. Ticked together, both are drawn; the comparison draws the national government's, "South Africa (national)" in its legend. The two are never joined: general government's was 1.07 to 1.16 times the national government's from 2016 to 2026.

- **National government, from the end of 1946.** The Bank for International Settlements' figure at each quarter's end, at nominal value, on FRED ([QZAGANXDCA](https://fred.stlouisfed.org/series/QZAGANXDCA)): R6.21 trillion in 2026-Q2, 74.6 % of GDP; 23.9 % in 2009-Q1, its lowest since 1960, and 75.7 % in 2025-Q3, its highest. ⚠ The BIS and FRED title it general government's. It is 1.005 times the National Treasury's own gross loan debt at 2026-03-31, with none of the municipalities' in it. Before 1959 its quarters lie on straight lines between Decembers; before 1991 it stands about 13 % above the Treasury's own figures, by the same ratio at each of four year ends compared, so it was scaled up there to meet a break.
- **General government, from 2016-Q1.** The World Bank's [Quarterly Public Sector Debt](https://www.worldbank.org/en/programs/debt-statistics/qpsd) (gross debt at nominal value, series DP.DOD.DECT.CR.GG): R6.92 trillion in 2026-Q1, 84.3 % of GDP. Of it, R5.98 trillion is bonds and loans, less than the national government's own, since what one part of government holds of another's bonds is taken out; the rest is unpaid bills (0.50), pension and insurance schemes (0.33) and special drawing rights (0.10). ⚠ The World Bank has figures from 2010, not drawn: they fall by 5.7 % at 2016-Q1, a quarter in which the debt rose, and it gives no reason.
- **Not in either:** the state's companies, Eskom and Transnet above all, some R0.76 trillion in 2026-Q1 by the World Bank's figures. From 2023/24 to 2025/26 the Treasury lent Eskom R220 billion towards its debts, which is in the national government's.

## Brazil

BIS's measure, ticked at the start: what the federal government, the states and the municipalities owe, every Treasury bond in it. Central bank's measure: the same, but of the Treasury bonds the central bank holds, only those it has lent out against deposits. Ticked together, both are drawn; the comparison draws the BIS's. The two are never joined: the first was 1.04 to 1.21 times the second from 2006 to 2026.

- **BIS's measure, from 1998-Q1.** General government's gross debt at nominal value, at each quarter's end, on FRED ([QBRGANXDCA](https://fred.stlouisfed.org/series/QBRGANXDCA)): R$12.63 trillion in 2026-Q2, 95.1 % of GDP; 41.2 % when it begins, its lowest, and 96.0 % in 2020-Q4, its highest. The IMF's figure is the same. The central bank keeps it up as well, as its "method used to 2007" ([series 4502](https://api.bcb.gov.br/dados/serie/bcdata.sgs.4502/dados?formato=json)).
- **Central bank's measure, from 2006-12.** At each month's end ([series 13761](https://api.bcb.gov.br/dados/serie/bcdata.sgs.13761/dados?formato=json), from Banco Central do Brasil): R$10.81 trillion in 2026-Q2, 81.4 % of GDP, and R$11.27 trillion at the end of 2026-10. It is the debt Brazil quotes, and the World Bank's figure for Brazil.
- **⚠ What lies between them: the central bank's own holding.** At the end of 2026-10 it held R$3.00 trillion of Treasury bonds, by [its table](https://www.bcb.gov.br/content/estatisticas/Documents/Tabelas_especiais/Divggnp.xlsx), and had lent R$1.36 trillion of them to the banks against deposits. The other R$1.63 trillion is the whole difference between the two measures on that day; it was R$1.82 trillion in 2026-Q2. Other nations' debts count the bonds their central banks have bought, so the BIS's measure is the one to set beside them.
- **Percentages printed elsewhere can differ a little** for the same debt, being taken over the GDP known at the time: the BIS prints 95.8 % for 2026-Q2.
- **Not in either:** the debts of the state's companies.

## Switzerland

Face value, ticked at the start, is what the Confederation, the cantons, the municipalities and the social security funds owe, at the amount to be repaid. Market value is the same debt with its bonds at the day's prices, so it falls when yields rise. Both are worked out by the Bank for International Settlements (BIS). Ticked together, both are drawn. The levels of government are at face value alone, and the comparison draws either.

- **Face value.** On FRED ([QCHGANXDCA](https://fred.stlouisfed.org/series/QCHGANXDCA)): CHF206 billion in 2026-Q2, 23.2 % of GDP, the least since the line begins; CHF230 billion at its highest (2004) and 46.7 % of GDP (1998).
- **⚠ 1990 to 2007: one figure a year.** The series has every quarter, but to 2007 those between lie on a straight line from one year's end to the next. So only the year ends, which equal the Federal Finance Administration's, are taken from it, and the line is drawn between them. From 2008-Q1 each quarter is the BIS's own.
- **Market value, when ticked under Aggregate debts** ([QCHGAMXDCA](https://fred.stlouisfed.org/series/QCHGAMXDCA)), at the year ends from 1995 to 1999, between which its quarters too lie on straight lines, and at each quarter's end from 2000-Q1: CHF222.9 billion in 2026-Q2, 8.4 % over the face value, where every other nation's but Italy's is under it; 15.5 % over at the most (2020-Q1).

## Sweden

Face value, ticked at the start, is what central government, the regions and municipalities and the social security funds owe, consolidated, at the amount to be repaid. Market value is the same debt with its bonds at the day's prices, worked out by the Bank for International Settlements (BIS), so it falls when yields rise. Ticked together, both are drawn. The levels of government are at face value alone, and the comparison draws either.

- **Face value**, in kronor: SKr 2,396 billion in 2026-Q2, 35 % of GDP; 69 % at its highest (1996) and 31 % at its lowest (2023-Q3).
- **From 1996-Q1: Eurostat's quarters** ([gov_10q_ggdebt](https://ec.europa.eu/eurostat/databrowser/view/gov_10q_ggdebt/default/table?lang=en)). They equal the Bank for International Settlements' figures in all 122 quarters.
- **1995: the ECB's year end**, SKr 1,310 billion.
- **Market value, when ticked under Aggregate debts, from 1996-Q1.** The BIS's, [QSEGAMXDCA](https://fred.stlouisfed.org/series/QSEGAMXDCA) on FRED: SKr 2,364.6 billion in 2026-Q2, 1.3 % under the face value; 10.6 % over it at the most (2005-Q2), 2.2 % under at the least (2026-Q1).

## New Zealand

What central and local government and the social security funds owe, at nominal value, in New Zealand dollars: the Bank for International Settlements' figure at each quarter's end from 1989-Q4, on FRED ([QNZGANXDCA](https://fred.stlouisfed.org/series/QNZGANXDCA)). NZ$238.7 billion in 2026-Q2, 52 % of GDP; 53 % the quarter before, its highest, and 16 % at its lowest (2008-Q3).

## Iceland

What central and local government and the social security funds owe, at each year's end, in krónur: IKr2,800.7 billion at the end of 2025, 56 % of GDP. 27 % at its lowest (1987); 67 % at the end of 2007, 109 a year later, after the three large banks failed, and 137 % at its highest (2011). No source has it by the quarter.

- **From 1998: worked out from Statistics Iceland's figures**, the debt securities and the loans in its table of general government's financial assets and liabilities ([THJ05181](https://px.hagstofa.is/pxen/pxweb/en/Efnahagur/Efnahagur__fjaropinber__fjarmal_opinber__fjarmal_opinber/THJ05181.px/), CC BY 4.0), added up. Its insurance reserves and accounts payable aren't counted. The sum is the program's own; the IMF's gross debt is the same in every year to 2025.
- **1982 to 1997: the IMF's gross debt** ([ISL.GGXWDG.A](https://api.imf.org/external/sdmx/2.1/data/IMF.RES,WEO/ISL.GGXWDG.A)), from its World Economic Outlook. ⚠ That database holds the IMF's forecasts as well, so nothing after 1997 is taken from it.
- **⚠ The step in 1999**, from IKr265 billion to 498, is a change in what is counted: the state's Housing Financing Fund, begun on 1999-01-01, is government from then on.

## Poland

Face value, ticked at the start, is what central and local government and the social security funds owe, consolidated, at the amount to be repaid. Market value is the same debt with its bonds at the day's prices, worked out by the Bank for International Settlements (BIS), so it falls when yields rise. Ticked together, both are drawn. The levels of government are at face value alone, and the comparison draws either.

- **Face value**, in złotys: zł 2,598 billion in 2026-Q2, 64 % of GDP, the highest it has been; 35 % at its lowest (2001-Q2).
- **From 2000-Q1: Eurostat's quarters** ([gov_10q_ggdebt](https://ec.europa.eu/eurostat/databrowser/view/gov_10q_ggdebt/default/table?lang=en)).
- **1995 to 1999: the ECB's year ends** ([GFS](https://data.ecb.europa.eu/data/datasets/GFS/GFS.A.N.PL.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T)), zł 164 billion at the end of 1995. At the year ends both have they are within 0.001 % of each other, so nothing is scaled at the join.
- **Market value, when ticked under Aggregate debts, from 1998-Q4.** The BIS's, [QPLGAMXDCA](https://fred.stlouisfed.org/series/QPLGAMXDCA) on FRED: zł 2,581.7 billion in 2026-Q2, 0.6 % under the face value; 8.5 % over it at the most (2015-Q1), 9.8 % under at the least (2022-Q3).

## Czechia

Face value, ticked at the start, is what central and local government and the social security funds owe, consolidated, at the amount to be repaid. Market value is the same debt with its bonds at the day's prices, worked out by the Bank for International Settlements (BIS), so it falls when yields rise. Ticked together, both are drawn. The levels of government are at face value alone, and the comparison draws either.

- **Face value**, in koruny: Kč 3,842 billion in 2026-Q2, 44 % of GDP; 45 % at its highest (2013-Q1) and 12 % at its lowest (1996).
- **From 2000-Q1: Eurostat's quarters** ([gov_10q_ggdebt](https://ec.europa.eu/eurostat/databrowser/view/gov_10q_ggdebt/default/table?lang=en)).
- **1995 to 1999: the ECB's year ends** ([GFS](https://data.ecb.europa.eu/data/datasets/GFS/GFS.A.N.CZ.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T)), Kč 217 billion at the end of 1995. The two are equal at every year end both have.
- **Market value, when ticked under Aggregate debts, from 1998-Q4.** The BIS's, [QCZGAMXDCA](https://fred.stlouisfed.org/series/QCZGAMXDCA) on FRED: Kč 3,722.4 billion in 2026-Q2, 3.1 % under the face value; 15.5 % over it at the most (2015-Q1), 11.0 % under at the least (2022-Q2).

## Hungary

Face value, ticked at the start, is what central and local government and the social security funds owe, at the amount to be repaid. Market value is the same debt with its bonds at the day's prices, worked out by the Bank for International Settlements (BIS), so it falls when yields rise. Ticked together, both are drawn. The levels of government are at face value alone, and the comparison draws either.

- **Face value**, in forints, by the quarter from the end of 1969: Ft 67,864 billion in 2026-Q2, 76 % of GDP; about 90 % at its highest (1995-Q1), 52 % at its lowest since 1980 (2001).
- **From 1995-Q1: Eurostat's quarters** ([gov_10q_ggdebt](https://ec.europa.eu/eurostat/databrowser/view/gov_10q_ggdebt/default/table?lang=en)).
- **1969-Q4 to 1994-Q4: the Bank for International Settlements' quarters**, as FRED copies them ([QHUGANXDCA](https://fred.stlouisfed.org/series/QHUGANXDCA)): Ft 70 billion at the end of 1969. Since 1995 the BIS's figures are 0.974 to 1.000 of Eurostat's, and equal to them in 1995, so nothing is scaled at the join.
- **⚠ A step in 1995-Q1**, from Ft 3,909 billion to 4,395, 12 % in a quarter, where the two sources meet. The BIS's own figures take the same step, so it isn't made by the join. Its reason isn't known.
- **Market value, when ticked under Aggregate debts, from 1969-Q4.** The BIS's, [QHUGAMXDCA](https://fred.stlouisfed.org/series/QHUGAMXDCA) on FRED: Ft 67,749 billion in 2026-Q2, 0.2 % under the face value; 13.5 % over it at the most (2015-Q1), 12.4 % under at the least (2022-Q3). ⚠ To 1996-Q1 it stands 0.5 to 1.8 % over the face value in every quarter, so it says little of the bonds' prices in those years; it is drawn as the BIS gives it.
- As a share of GDP it begins in 1980, with GDP; per person in 1995, with the population.

## Romania

What central and local government and the social security funds owe, consolidated and at nominal value, in lei: lei 1,196 billion in 2026-Q2, 59 % of GDP; 7 % at the end of 1995, its lowest, and 12 % at the end of 2007.

- **From 2000-Q1: Eurostat's quarters** ([gov_10q_ggdebt](https://ec.europa.eu/eurostat/databrowser/view/gov_10q_ggdebt/default/table?lang=en)).
- **1995 to 1999: the ECB's year ends** ([GFS](https://data.ecb.europa.eu/data/datasets/GFS/GFS.A.N.RO.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T)), lei 0.5 billion at the end of 1995. At the year ends both have they are within 0.002 % of each other, so nothing is scaled at the join.
- **Not the IMF's**, whose yearly debt for Romania stands up to 31 % from Eurostat's.

## The European Union

What the 27 members' central, state and local governments and social security funds owe, each member's consolidated and at nominal value, added up in euros: €15,951 billion in 2026-Q2, 83 % of GDP; 91 % at its highest (2021-Q1) and 62 % at its lowest (the end of 2007).

- **From 2000-Q1: Eurostat's quarters** ([gov_10q_ggdebt](https://ec.europa.eu/eurostat/databrowser/view/gov_10q_ggdebt/default/table?lang=en)).
- **1995 to 1999: the European Central Bank's year ends** ([GFS](https://data.ecb.europa.eu/data/datasets/GFS/GFS.A.N.B6.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T)), €4,447 billion at the end of 1995. At the year ends both have, from 2000, the two are within 0.08 % of each other, so nothing is scaled at the join.
- **⚠ Not the Union's own debt.** The bonds the European Commission issues, for the recovery fund of 2020 among other things, are owed by the Union and aren't in the members' figures.

## How the program keeps these figures

Each source's figures are kept in the program as the source published them. A job on GitHub asks every live source each day and adds the new figures; a revision of older ones waits for review before it is taken. When a chart is drawn, the program takes only the newest figures from each source and draws the older ones from what it holds: those from 24 months before the last figure it holds where the source revises its figures (GDP, debt, interest, population and the mortgage rates from surveys), from two months before where it doesn't (the yields, and the rates that are set or traded). If a source doesn't answer, the chart is drawn from what the program holds, with a warning naming the source and its last date. Statistics Canada is checked once a day: on a day it doesn't answer, it is asked nothing more until the next day in Ottawa, and where another source publishes the same figures (the consumer price index at the Bank of Canada, GDP in the IMF's copy at FRED, interest, consolidated and federal, at the IMF itself), that source's newer figures follow Statistics Canada's last, and the warning names them. The sources that have stopped (Statistics Canada's old tables, Historical Statistics of Canada, the Bank of Canada's historical tables, the Bank of England's dataset, and the series the Federal Reserve, the Bundesbank and the ECB no longer update) are kept as they were last published, and asked nothing.
