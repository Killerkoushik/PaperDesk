# Synthetic news and event outcomes

Choose **News** in the standalone dashboard. The default snapshot uses generated fixture records. Choose **40 min silence** for a hypothetical veto recheck without new polls. The historical outcome studies and hourly counts remain anchored at the snapshot. An existing material block remains in force during silence. Other markets move to UNKNOWN if a required source has expired.

## Local replay

From the project root use a fresh directory. Exporting HTML leaves the dashboard server stopped.

```sh
python3 -B -m campaign.news /tmp/desk-news-example
python3 -B -m campaign.news /tmp/desk-news-example --verify
python3 -B -m dashboard --news /tmp/desk-news-example --export /tmp/news-rehearsal.html
python3 -B -m unittest tests.test_news_offline -v
```

The CLI writes raw.json, raw.sha256, registry.json, news.db and report.json. The raw JSON preserves the text of each synthetic UTF-8 response, including failures, and the market inputs. Replaying checks the raw hash, configuration, all four derived tables and final report. Keep a separate trusted copy of the checksum for protection against replacement of both files. Missing or altered reports disable the persisted news view.

## Data and timing

- The versioned registry in campaign/news.py is limited to generated fixture sources. Its approval metadata describes the simulation only. It grants no real data rights. Addresses are inert. No network client, external tool, model, operating system service or exchange is invoked.
- The fixture adapter accepts a chronologically ordered sequence of source, received (UTC milliseconds), body (JSON array text) and optional status, elapsed_ms and redirect. HTML, off-source redirects, responses above 2 MB and simulated latency over 10 seconds fail. A 304 needs a previous success. Poll scheduling is available through due() for replay drivers. It supports 15-minute primary, 30-minute wire and hourly protocol cadences and a five-minute minimum for stress-triggered primary polling. The saved example uses a scripted timeline.
- Each notice includes title, pair and fixture URL. Optional event IDs distinguish concurrent incidents. Keep IDs, event types and pairs consistent across revisions, including resolution and dispute records. A normalized title and lead fingerprint is the fallback for identical syndication. Origin is supplied by the fixture. Copies from one origin count once. Independent source attribution still requires external validation.
- Primary reports or two distinct origins confirm claims. Regulatory action requires a primary source. Timed outages expire after the supplied window plus a 30-minute maintenance buffer. S3 blocks require explicit primary resolution. The dashboard exposes evidence and conflicting notices. Unclassified notices remain visible for review. Required-source freshness uses the original successful receipt and expires after 30 minutes.
- The application stores snapshots per receipt and samples the last 24 hours on an hourly grid. Counts describe sampled veto states. The news exercise does not write to the execution ledger or change the existing primary controls. Its event model is a separate research view. The existing prospective shadow portfolio continues using campaign.intelligence and its own configured input records.

## Study method

For each confirmed event the first UTC hour boundary at or after first receipt anchors a 49-point path covering ±24 hours. Samples use the first available quote per UTC hour through the analysis cutoff. Missing hours remain gaps. The study computes midpoint return from the event hour to +24 hours and records spread and depth in INR. A full day plus the last observation hour must have elapsed. Controls use the most recent 20 complete earlier windows at the same UTC hour and weekday/weekend category, excluding centers within 48 hours of a recorded event for that market. Control windows can overlap each other. No causal or profitability conclusions follow.

For a local synthetic stream use `campaign.news.observed_rows(path, now)` against a database written by dashboard.stream. This read-only iterator derives depth as the smaller total notional of the two recorded book sides. Supply it to `campaign.news.build(fresh_directory, receipts, rows, now)` with aligned synthetic records. A short stream yields pending or incomplete studies. The default demo uses 100 days of independent synthetic history to exercise complete comparisons. No real history is mixed into it.

## Evidence and limitations

The separate test set has 72 generated headlines made from 24 templates repeated across three assets. It yielded 36 S3 true positives, 36 true negatives, zero false negatives and zero false positives. This is a deterministic regression result. The templates are repetitive and were written alongside the classifier. They provide no independent estimate of real-world recall. Before any external evaluation, validate independent labeled sources, parsers, terms, adversarial content and origin independence. Real HTTP ingestion, live alerts and automatic veto adoption are outside this offline module.
