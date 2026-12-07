---
name: "compare"
description: Compare two or more topics, products, tools or options and deliver one markdown artifact with a detailed specifications table, a separate pros and cons table, and a short precise summary of which one to choose. Use this skill whenever the user types /compare (with or without arguments), or asks to compare, contrast, or choose between things ("X vs Y", "which is better", "difference between", "help me pick"), even if they do not say "table". Asks a few relevant questions first when the answer would change the recommendation. Always ends with a Sources section linking official pages and relevant comparison or benchmark sites. Supports arguments such as help, quick, ask, deep, for, budget, weights, score, region, only, offline and nosources.
---

# compare

Turn a "X vs Y" question into a decision-ready markdown document: a detailed specifications table, a pros and cons table, and a short verdict. The reader wants to decide, not to read a review. Accurate, current and brief beats exhaustive.

## Invoking the skill

Syntax: `/compare <item A> vs <item B> [vs <item C> ...] [arguments]`

Items may also be given as a list or in a natural sentence ("compare Postgres and MySQL for a small SaaS"). Arguments are optional, can appear in any order after the items, and combine freely.

| Argument | Meaning |
|---|---|
| `help` | Show this argument list and stop. Do nothing else. |
| `quick` | Skip all questions, assume sensible defaults, keep tables compact (about 8 to 12 spec rows). |
| `ask` | Always ask the clarifying questions first, even if the request looks clear. |
| `deep` | Extended spec table (20 or more rows grouped by category), extra pros/cons detail, and a longer Sources section (more sites, direct comparison pages). |
| `for: <use case>` | Tailor spec rows, pros/cons and verdict to this use case (for example `for: gaming`, `for: small team`). |
| `budget: <amount>` | Budget limit. Flag options that exceed it and weigh price in the verdict. Include the currency. |
| `weights: a=40,b=30,...` | Priority weights in percent (for example `weights: price=40,battery=30,camera=30`). Implies `score`. |
| `score` | Add a scored comparison (1 to 10 per criterion, plus a weighted total) before the summary. |
| `region: <country>` | Use prices, availability and models for this country. |
| `only: <aspects>` | Limit the spec table to these aspects (for example `only: performance,price,battery`). |
| `offline` | Do not use web search; answer from existing knowledge and say the data may be outdated. Sources then lists only well-known sites, unverified. |
| `nosources` | Leave out the Sources section. |

### The `help` argument

If the arguments contain `help` (for example `/compare help`), reply with exactly the argument table above, preceded by the syntax line, and a short examples block. Do not ask questions, do not search, do not create a document. Always keep this table in sync with the real arguments: any argument added to this skill later must be added here with its description.

Examples to show under the table:

```
/compare iPhone 17 vs Pixel 11 budget: 80000 INR region: India
/compare Postgres vs MySQL vs SQLite for: small SaaS quick
/compare Home Assistant vs OpenHAB deep
/compare Ryzen 7 7700 vs Core i5-14600K nosources
/compare React vs Vue weights: learning=40,ecosystem=40,performance=20
```

## Workflow

1. **Parse the request.** Identify the items (2 to 5) and any arguments. If there is only one item, ask what to compare it with. If there are more than 5, ask the user to narrow down, or compare the top 5 and say which were left out.
2. **Classify the items.** Products (phones, laptops, cars, services) and abstract topics (languages, frameworks, methods, concepts) need different rows; see the spec table rules.
3. **Ask clarifying questions when needed** (see below). Skip them with `quick`; force them with `ask`.
4. **Gather current data.** Unless `offline` is set, use web search for anything that changes: prices, models, versions, availability, benchmarks, ratings. Search each item separately, favour official specification pages and reputable reviews over aggregators. Never fill gaps from memory for fast-changing facts.
5. **Collect sources** while searching (see the Sources section rules): the official page of each item, plus the best comparison or benchmark sites for the category.
6. **Build the three parts** (specs table, pros and cons table, summary), plus the score table if `score` or `weights` is set.
7. **Run the final check**, then deliver.

## Clarifying questions

Ask only when the answer would change the recommendation and cannot be inferred from the request or the conversation. Rules:

- At most 3 questions, asked together in one message, each with 2 to 4 short answer options when possible. If a tappable-choice tool is available, use it; otherwise a short numbered list.
- Typical useful questions: main use case, budget, region (when prices or availability matter), top priority (price, performance, durability, ease of use), must-have features or deal-breakers, current setup the option must work with.
- Never ask what is already stated in the request, in earlier messages, or by an argument (`for`, `budget`, `region`, `weights`).
- If the user does not answer or says "just compare", proceed with stated assumptions listed in one line at the top of the summary.

## The three parts

### 1. Specifications table

- One table: first column is the aspect, then one column per item, in the order the user gave.
- Group rows by category using a bold category row (for example **Performance**, **Display**, **Price**, **Support**). Use the same unit and format for every item in a row.
- **Products:** hard specifications first (dimensions, capacity, performance figures, battery, ports, warranty), then price (with currency and region) and availability.
- **Topics, tools or concepts:** use criteria rows (purpose, learning curve, performance, ecosystem or community, cost or licence, scalability, maturity, typical use cases, main limitation).
- Mark the best value in each row with bold when one clearly wins. Do not bold ties.
- If a value is unknown or unconfirmed, write `—`. Never guess a number. If a figure is an estimate, say so in the cell.
- Default length is about 12 to 18 rows; `quick` is 8 to 12; `deep` is 20 or more; `only:` limits rows to the named aspects.

### 2. Pros and cons table

- A separate second table with the columns: Item, Pros, Cons.
- One row per item, with 3 to 5 short points per cell separated by `<br>`, each starting with `✅` for pros and `❌` for cons.
- Points must be specific and comparative ("longer battery life than B"), not generic ("good quality"). Tie them to the `for:` use case when given.

### 3. Summary: which one to choose

- Short and decisive: a one-line overall verdict, then one "Choose X if..." line per item, covering the realistic scenarios. Total at most about 6 lines.
- Name a clear winner for the stated use case, budget or weights. If it truly depends, say on what, in one line. Do not hedge with "both are good".
- Add a one-line assumptions note if questions were skipped or unanswered.
- Optional: if a clear runner-up or a deal-breaker exists, mention it in one extra line.

### Score table (only with `score` or `weights`)

Place it between the pros and cons table and the summary. Rows are criteria (taken from the weights or the main spec categories), columns are items, scores are 1 to 10, with a weight column and a final weighted total row. Weights must add up to 100; if they do not, normalise them and say so. The summary must agree with the scores.

## Sources section

Every document ends with a `## 🔗 Sources` section (skip only with `nosources`). Its job is to let the reader open the full interactive charts and official data themselves. Two groups of links, as short bullet lists with the link text set to the page title:

1. **Official pages:** the manufacturer, vendor or project page for each item (product page, specification sheet, documentation, release notes). For processors use the official page (for example Intel ARK or AMD's product page).
2. **Comparison and benchmark sites:** websites that show side-by-side comparisons, charts or benchmarks for this category. Prefer a direct comparison page for the exact items when the site supports it; otherwise link the site's relevant page.

Rules:
- Links must come from the search results or from pages you opened. Never construct or guess a URL. If a direct comparison page cannot be confirmed, link the site's main compare or chart page instead. With `offline`, list only well-known sites from the starting points below and state that the links are unverified.
- Use the format `[Page title](url)`, followed by a few words on what the page shows when it is not obvious.
- Normal length is 2 to 4 official links (one per item) and 2 to 3 comparison sites. `deep` allows more.
- Only include sites that really cover the items. No spam, no SEO aggregators, no paywalled pages unless nothing else exists.

Starting points by category (hints for what to search for, not a fixed list; always confirm the page exists and covers the items):

| Category | Comparison or benchmark sites to look for |
|---|---|
| Mobile phones | Smartprix compare page, GSMArena, Kimovil |
| Processors (CPU) | PassMark CPU Benchmark Charts (cpubenchmark.net), Geekbench Browser, Intel ARK or AMD product page |
| Graphics cards (GPU) | PassMark video card benchmarks, TechPowerUp GPU Specs |
| Laptops | Notebookcheck, RTINGS, manufacturer spec pages |
| TVs, monitors, headphones | RTINGS compare tools |
| Cars (India) | CarDekho or CarWale compare pages, manufacturer pages |
| Databases | DB-Engines system comparison |
| Programming languages, frameworks, libraries | Official docs, npm trends (JS packages), Stack Overflow Developer Survey, project repositories |
| Cloud services and SaaS | Official pricing and feature pages, independent review sites |
| Generic fallback | Versus.com, Wikipedia comparison articles |

The two reference examples from the user, to mirror in style:

- [Compare Mobile Phones | Mobile Phone Comparison | Smartprix](https://www.smartprix.com/mobiles/compare.php)
- [PassMark Software - CPU Benchmark Charts](https://www.cpubenchmark.net/)

## Output format

Deliver as a single markdown file, shown as an artifact when the platform supports artifacts. Follow the same style as the user's other markdown skills:

- Exactly one H1: `Item A vs Item B (vs Item C)`, no emoji.
- H2 sections, each with a unique fitting emoji first, in this order: `## 🎯 Overview` (one or two lines: what was compared, the use case, region and date of the data, assumptions), `## 📊 Specifications`, `## ⚖️ Pros and Cons`, `## 🧮 Scores` (only if requested), `## ✅ Which One to Choose`, and `## 🔗 Sources` (always, unless `nosources`; official pages first, then comparison and benchmark sites, as described in the Sources section rules).
- End every H2 section with a horizontal rule (`---`).
- After the last separator add the date line, nothing after it:

```
---
Date: YYYY-MM-DD
```

Use today's date from the conversation context.

- Wide tables stay as plain markdown tables; keep cell text short so they remain readable.
- English, concise and neutral. No marketing language.

## Final check before delivering

- Every item has a value or `—` in every spec row; units are consistent.
- Prices carry a currency and a region, and the data date is stated.
- The pros and cons table is separate from the specs table and each point is specific.
- The summary names a clear pick (or the exact condition it depends on) and matches the tables and scores.
- Arguments were all honoured (`for`, `budget`, `region`, `only`, `weights`, and so on).
- The Sources section is present (unless `nosources`), every link was found in search or opened, and each site really covers these items.
- Format rules are met: single H1 without emoji, unique emoji per H2, separator after every H2, date line last.

## Delivery

1. **Real file.** If you can create files, save `compare-<slug>-<YYYY-MM-DD>.md` (lowercase slug with hyphens, built from the item names) and present it for download. Also show it as an artifact in the chat when the platform supports artifacts.
2. **Canvas or document.** If you cannot create files but can open a Canvas or document, put the full markdown there and mention the export option.
3. **Code block.** Otherwise output the full markdown in one code block and state the file name to save it under.

Keep the reply after delivering to one or two lines: what was compared and the one-line pick. Do not repeat the tables in the chat.
