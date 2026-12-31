# Private data

Four U.S. share-price indexes whose owners don't allow them to be published: the S&P 500, the Dow Jones Industrial Average, the Nasdaq Composite and the Nasdaq-100, each at every day's close. They are for the person at the computer, for their own use, so the window alone has them, behind a password. The web page has none of it.

## The password

In the window, press Settings and unfold **Private data**.

- **The first time** no password is set: the one you type there becomes it, and Private data opens.
- **After that** the password opens it, for as long as that window is open. The next window asks again.
- **Once open**, "Change password to new value (optional):" stands in its place. Type a new one to change it; left blank, the password stays as it was.

"Show" beside the box shows what is typed. After five wrong passwords in a row the box takes no other for a minute.

Only a hash of the password is kept, in the file `private_data.json` in the program's settings folder (`%APPDATA%\ratesplot`). A hash can confirm that a password matches, but the password can't be worked back from it, except by trying one guess after another, and each guess is made slow on purpose. A long password is safe from that; a short one less so.

**Forgotten?** Delete that file, and set a new password. Nothing is lost with it.

## The charts

Once open, a block Private data stands under Equities, with a box for each index. A box ticked gives the index a tab and a chart of its own, which works as those of the [nations' share prices](?help=share-prices) do: the index in U.S. dollars and in the currency of each other nation ticked, every line at 100 on the first day in the window they all have, adjusted for inflation if Exchange rates and Inflation adjusted under it are ticked. Two things differ: the figures are by the day, not the month, and in another currency each day's is multiplied by that day's rate.

On the Compare tab with Share prices chosen, those ticked are drawn beside the nations' indexes. Those are monthly averages, so there an index by the day is set to 100 on the average of its own days in the first month all lines have, not on one day's close.

A zoom moves the dates alone: these charts have no Top and Bottom of their own. At least one nation, commodity, share index or company stays ticked beside them.

The first day of each: the S&P 500 and the Dow, the last ten years only, all that their owner lets FRED show; the Nasdaq Composite 1971-02-05; the Nasdaq-100 1986-01-02. None has dividends in it.

## Where the figures come from, and where they don't go

From [FRED](https://fred.stlouisfed.org/), with your own key (the variable `FRED_API_KEY`); without one these charts are not drawn, and the message log says why. FRED marks all four "Copyrighted: Pre-approval required", which allows a person's own, non-commercial use and nothing more. So:

- **Not on the disk.** They are read again in each window and held in its memory alone. If FRED doesn't answer, there is no older copy to draw from.
- **Not in the command line, the web page's address, or what is remembered.** Those draw the rest of your charts, without them, and a line that names one is refused.
- **Not on the web page**, with a password or without: FRED's terms forbid putting such figures on any site.

A picture or a file you save with one of them in it says so, with the owner's name: "Private data, for personal use only". The password changes nothing in that: giving such a file to someone else would need the owner's permission.
