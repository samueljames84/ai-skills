# compare

An AI skill that compares two or more topics, products, tools or options and delivers one markdown artifact with:

1. A **detailed specifications table**
2. A separate **pros and cons table**
3. A **short, precise summary** of which one to choose

If the answer depends on your needs, the skill asks a few relevant questions first (at most 3) to fine-tune the result.

## Install

1. Zip the `compare` folder so that `SKILL.md` sits inside a folder named `compare` (a ready `compare.zip` is provided).
2. In Claude, open **Settings, Capabilities, Skills** and upload the zip.
3. Make sure the skill is switched on.

For other tools, copy the `compare` folder into that tool's skills directory.

## Usage

```
/compare <item A> vs <item B> [vs <item C> ...] [arguments]
```

You can also ask naturally, for example "compare Postgres and MySQL for a small SaaS".

## Arguments

| Argument | Description |
|---|---|
| `help` | Show the argument list and stop. |
| `quick` | Skip questions, assume sensible defaults, compact tables (about 8 to 12 rows). |
| `ask` | Always ask the clarifying questions first. |
| `deep` | Extended specs (20 or more rows), more pros/cons detail, and a longer Sources section. |
| `for: <use case>` | Tailor everything to this use case, for example `for: gaming`. |
| `budget: <amount>` | Budget limit, with currency. Over-budget options are flagged and price is weighed in the verdict. |
| `weights: a=40,b=30,...` | Priority weights in percent. Implies `score`. |
| `score` | Add a 1 to 10 scored table with a weighted total. |
| `region: <country>` | Use prices, availability and models for this country. |
| `only: <aspects>` | Limit the specs table to these aspects, for example `only: performance,price`. |
| `offline` | No web search; uses existing knowledge and warns that data may be outdated. Sources are unverified. |
| `nosources` | Leave out the Sources section. |

Arguments can be combined and written in any order after the items.

## Examples

```
/compare help
/compare iPhone 17 vs Pixel 11 budget: 80000 INR region: India
/compare Postgres vs MySQL vs SQLite for: small SaaS quick
/compare Home Assistant vs OpenHAB deep
/compare Ryzen 7 7700 vs Core i5-14600K nosources
/compare React vs Vue weights: learning=40,ecosystem=40,performance=20
/compare Raspberry Pi 5 vs Intel N100 mini PC only: performance,power,price
```

## Output

A single markdown file named `compare-<slug>-<YYYY-MM-DD>.md`, also shown as an artifact, with these sections:

- 🎯 Overview (what was compared, use case, data date, assumptions)
- 📊 Specifications
- ⚖️ Pros and Cons
- 🧮 Scores (only with `score` or `weights`)
- ✅ Which One to Choose
- 🔗 Sources (always, unless `nosources`): official pages for each item, plus comparison and benchmark sites for the category

## Sources section

Every document ends with a Sources section so you can open the full charts yourself:

- **Official pages** of each item (product page, spec sheet, docs, Intel ARK or AMD page for processors)
- **Comparison and benchmark sites** that fit the category, for example:
  - Mobiles: [Compare Mobile Phones | Mobile Phone Comparison | Smartprix](https://www.smartprix.com/mobiles/compare.php)
  - Processors: [PassMark Software - CPU Benchmark Charts](https://www.cpubenchmark.net/)
  - Others the skill looks for: GSMArena, Geekbench Browser, TechPowerUp, Notebookcheck, RTINGS, DB-Engines, CarDekho or CarWale

Links come from live search results and are never guessed. Use `nosources` to skip the section.

## Notes

- Current prices and specifications come from web search unless you pass `offline`.
- Unknown values are shown as `—`, never guessed.
- When you add a new argument to the skill, also add it to the `help` table in `SKILL.md` and to this README.
