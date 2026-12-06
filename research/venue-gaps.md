# Venue gaps, closures and reopenings

The website used to list productions by opening year. That made a long run look
like a dark theatre: the Majestic, for example, appeared to jump from 1988 to
1996 to 2024 even though *The Phantom of the Opera* played there continuously
from 26 January 1988 to 16 April 2023.

The dataset is now read by **run dates**, not opening years. Venue pages show a
run-based occupancy record, a list of recorded dark periods of a year or more,
and sourced history notes from `data/venues.json` (23 canonical buildings).

## What the sweep found

- **223 recorded venue names collapse to 197 buildings** once `Theatre` /
  `Theater`, `(Broadway)` suffixes and historic renames are merged.
- **Majestic Theatre:** no 1996–2024 closure. *The Phantom of the Opera* ran
  1988–2023; *Gypsy* opened in 2024.
- **Winter Garden Theatre:** the apparent 2000–2014 gap was missing venue data.
  *Mamma Mia!* opened there in 2001 and transferred to the Broadhurst in 2013;
  *Rocky* opened in 2014.
- **Imperial Theatre:** the apparent 1990–2003 gap was *Les Misérables*, which
  moved from the Broadway Theatre to the Imperial in October 1990 and played
  there until May 2003.
- **Palace Theatre:** cinema use from 1932, brief live revivals, return to
  legitimate use in 1965/66, and a 1987–1991 restoration. The 1993–1999 gap is
  partly missing data: *Beauty and the Beast* played there from 1994 to 1999.
- **New Amsterdam Theatre:** left Broadway in 1937, spent decades as a cinema,
  was restored by Disney and reopened in 1997.
- **Vivian Beaumont Theater:** dark after the 1977 season until late 1980,
  renovated 1981–1983, and closed for COVID from March 2020 to late 2021.
- **Lyric Theatre:** the old house became a cinema in 1934; the current theatre
  opened in 1998 and later carried the Foxwoods name. These are different
  buildings sharing a name, so the long gap is not a single closure.
- **Helen Hayes Theatre:** the Little Theatre was renamed for Helen Hayes in
  1983. Merging the names removes a false split in the record.

## Corrections made to production records

Three productions had only one venue for a multi-house run:

- *Les Misérables*: Broadway 1987-03-12 → 1990-10-16; Imperial 1990-10-17 →
  2003-05-18.
- *Mamma Mia!*: Winter Garden 2001-10-18 → 2013-10-19; Broadhurst 2013-11-02 →
  2015-09-13.
- *Chicago*: Richard Rodgers 1996-11-14 → 1997-02-09; Shubert 1997-02-11 →
  2003-01-26; Ambassador 2003-01-29 → present.

## What remains uncertain

A recorded gap can mean a real closure, a change of use, a renovation, a
renaming, a venue transfer, or simply a production missing from the dataset.
The new notes distinguish the cases we can source. The Palace's missing
*Beauty and the Beast* run and other absent productions still need record-level
research before the occupancy timeline can be treated as complete.

Sources: Playbill production pages for run dates; Wikipedia theatre histories
for closures, renamings and restorations. Links are attached to each note in
`data/venues.json`.
