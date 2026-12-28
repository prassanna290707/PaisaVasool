# Data note: Spend It Right

**Format:** YouTube Shorts (up to 180 seconds) | **Result measure:** views | **Random seed:** 2027

## Summary

| Requirement | Minimum | This dataset |
|---|---|---|
| Creators with 40+ posts | 300 | 401 |
| Of those, creators who each cover 12+ months | 300 | 319 |
| Dates covered | 12 months | 1 Jan 2025 to 30 Apr 2026 (16 months) |
| Price bands | 3 of 5 | 5 of 5 |
| Posts | - | 115,756 |

Creators per price band, smallest to largest: 24, 47, 99, 74, 157.
Each post has a creator ID, date, title and views. Each creator has one follower count.

## Sources

| | YTShorts-92K | Extra Indian creators |
|---|---|---|
| From | [Kaggle](https://www.kaggle.com/datasets/cliancharrin/ytshorts-92k), [paper](https://arxiv.org/abs/2611.13002) | YouTube Data API v3, using our own scripts |
| Used here | 296 creators, 91,523 posts | 105 creators, 24,233 posts |
| Licence | CC0 1.0 (stated in its README) | YouTube API Services terms; data not shared |
| Views counted | 1 to 5 June 2026 | 27 December 2026 |

The API data is not in the repository. `find_channels.py` and `collect_shorts.py` (in `Data_Collection`) download it again, but view counts will have changed.

## How the extra creators were chosen

- 26 were suggested by an AI assistant (Gemini), then looked up through the API.
- 130 were found by API search, using Shorts posted from January to mid-March 2025. They were drawn at random from four subscriber bands under 1,000,000.
- Channels with fewer than 40 Shorts were dropped.
- 23 channels were removed after reading a sample of titles: shops and companies, reposts, song or clip channels, mass uploads and news. The list and reasons are in `build_dataset.py`.

## Splits

| Part | Dates | Posts |
|---|---|---|
| Training | 1 Jan 2025 to 8 Jan 2026 | 84,845 |
| Tuning | 9 Jan to 5 Mar 2026 (8 weeks) | 15,053 |
| Final test | 6 Mar to 30 Apr 2026 (8 weeks) | 15,858 |

- **Unseen creators:** 40 (10%), drawn at random with seed 2027 and left out of training and tuning. Listed below.
- **Plan dates:** 6, 13, 20 and 27 March, and 3 April 2026.
- The last post is more than 30 days before the first view count on 1 June 2026.

## Known gaps

1. **Views were counted on two dates.** The extra creators' posts had about seven more months to gain views. We compare each post with the same creator's usual result, which reduces this problem but does not remove it.
2. **View counting changed on 31 March 2025.** Earlier posts are marked `old_view_count`.
3. **Two exceptions in the test rules are used.** Follower counts were taken later, and earlier posts' final views are used once a post is at least 7 days old.
4. **Follower counts are later snapshots.** They are used only for prices and the most-followed baseline, never as a model input.
5. **Creators are not a random sample.** The Kaggle set covers Europe and North America and leans towards large channels. The extra set is Indian and depends on our search words.
6. **Deleted and private videos are missing.**
7. **Topics are broad.** Kaggle topics were labelled by its authors. Ours came from the search words, with clear errors corrected, so some may be wrong.
8. **Shorts only.** Results may not apply to long videos or other platforms.
9. **Paid posts are not reliably labelled,** so we predict a creator's next posts, not sponsored posts in particular.

Kaggle's ready-made race, gender and age columns are not used.

## Unseen creators (channel IDs)

- `UC0NkSnlCOhoODbykzZwpiDw`
- `UC4PooiX37Pld1T8J5SYT-SQ`
- `UC68VImYQ-DfXDT-j1wog5kg`
- `UC6D1L2vxEAg_Vi0JSxMBDgA`
- `UC8Vym8A6oGfC55nmgLFRgDw`
- `UCDb9H8rO-LSSKCbMltHmWGA`
- `UCDvlFgaKT0nM_78gPfKTscg`
- `UCFXSwZ5gSw6-ZdV83SniKBA`
- `UCFn2CWhGpkm7Y4D34-h4VSw`
- `UCGGHnahMp7CkQNCS7wzkklw`
- `UCJCy8K7DB6ehu5ez7Mq2vDg`
- `UCJgZJZZbnLFPr5GJdCuIwpA`
- `UCM4GJm2A0-u8baQKlsJrITA`
- `UCOrE6g6E4HwdUWaZeITOAaQ`
- `UCPD_bxCRGpmmeQcbe2kpPaA`
- `UCQKPOUsFsQBS9cWlJ6gYcpw`
- `UCRukXTSIZOw-9lT6ALTP8Zw`
- `UCSxwww962vBzRz_3r9IhVsg`
- `UCTEOhXeWWJKbn6gECB-irTQ`
- `UCTwUZR5zpTxoO43m2OGHDtA`
- `UCU8OIf07iKtysmsE0ecvaqA`
- `UCWRRffjmbEb01EVV7JfJ7Yw`
- `UCWsDFcIhY2DBi3GB5uykGXA`
- `UCWtIJGGkenMOPqC31p1xKUA`
- `UCXUOSiXlQRE-9NqSEEZgeZg`
- `UCZ3VJ-7LcKSOgO-CvHfrPvw`
- `UCaLquWPH3F_feiB6rlp_B3g`
- `UCauAwaT_wSBmUiZZOb6_cwQ`
- `UCb56KwsmsSS4myWKuY83mjQ`
- `UCdTmJfixCw7AzloweWTmCIQ`
- `UCl31nh9FGrKKGjKn8uaOasw`
- `UCmbP0Q_L9NzAQDz8voa4ZTw`
- `UCnVJHz7CwI50q7a4xzuFLVQ`
- `UCoaI5is-bILT3XVctKl5hpA`
- `UCpePibPtV2_lCWry4oYvFhA`
- `UCphTF9wHwhCt-BzIq-s4V-g`
- `UCq2-KQlAsDrJLGPFLXVXbGA`
- `UCrmWkC3GFSG3Sx1KwoymtsQ`
- `UCvTR2gs_KsiMzZ8JiJvX2GQ`
- `UCxPwFvvoJ66Ug_ZHyd3ljHA`
