# Live site audit — 12 December 2026

Audited ten important pages on the live GitHub Pages site, reproduced five
issues, and prepared and validated the fixes below. The owner authorized a
direct push to `main` and repository-memory updates on 12 December 2026 after
reviewing the audit. This report records the pre-release audit and local
regression checks; publication is performed through the repository's GitHub
Pages workflow and verified separately after the push.

## Coverage

| Page | Live URL | Result |
| --- | --- | --- |
| Homepage | https://pzm.ae/ | HTTP 200; structural checks pass; shared control fixes prepared |
| Service hub | https://pzm.ae/services/index.html | HTTP 200; structural checks pass; shared control fixes prepared |
| New devices | https://pzm.ae/services/brand-new.html | HTTP 200; photograph framing and mobile overlay fixes prepared |
| Used devices | https://pzm.ae/services/buy-used.html | HTTP 200; photograph framing and mobile overlay fixes prepared |
| iPhone catalogue | https://pzm.ae/services/buy-iphone.html | HTTP 200; stale prices and stock claims corrected locally |
| iPhone 18 | https://pzm.ae/iphone-18-pro-dubai.html | HTTP 200; enquiry-only pricing retained; shared menu fix prepared |
| PC builds | https://pzm.ae/services/gaming-pc.html | HTTP 200; structural checks pass; shared control fixes prepared |
| iPhone care | https://pzm.ae/services/iphone-device-care-al-barsha.html | HTTP 200; enquiry validation and generated WhatsApp link pass |
| MacBook care | https://pzm.ae/services/macbook-repair-al-barsha.html | HTTP 200; enquiry validation and generated WhatsApp link pass |
| Contact | https://pzm.ae/contact-us.html | HTTP 200; shared dialog and menu fixes prepared |

Live browser checks also covered the Arabic homepage, new stock, used stock and
iPhone care pages. Local verification additionally covered the Arabic iPhone
catalogue after correcting its stale prices.

The live pass used widths 1440, 390 and 320 pixels. The final local pass covered
all ten primary pages and five Arabic counterparts at 1440, 768, 390 and 320
pixels: 60 page/viewport combinations. All passed HTTP, image loading, overflow,
heading, JSON-LD parsing and mobile menu checks. All 58 distinct same-site link
destinations passed, including relative links and cross-page fragments.

## Confirmed issues and local changes

| ID | Priority | Reproduced issue | Local change |
| --- | --- | --- | --- |
| UI-01 | High | Some manufacturer images put a small device inside a much larger blank canvas, making equal thumbnail boxes look inconsistent. | Measured subject bounds for all 49 catalogue assets and used a CSS frame to scale each complete device consistently. No photo bytes, colours or proportions were changed. |
| UI-02 | Medium | The floating WhatsApp button obscures catalogue descriptions and prices on narrow screens. | Hide that floating control on narrow inventory layouts, where every product row already opens a product-specific enquiry. Other contact links remain. |
| UI-03 | Medium | Tab leaves the open WhatsApp dialog and reaches the background. | Contain Tab/Shift+Tab within the dialog, lock background scrolling, and restore focus and scrolling when it closes. Escape still closes it. |
| UI-04 | Medium | Escape does not close an open mobile menu. | Close the menu on Escape, restore focus to its button and return navigation actions to the bar. Menu accessible names and expanded state now follow its state. Open dialogs take precedence. |
| CONTENT-01 | High | The dedicated English/Arabic iPhone catalogue advertises old Pro/Pro Max/Air prices and unsupported current-stock claims. | Correct the listed new iPhone 17 Pro Cosmic Orange 256GB eSIM price to AED 4,700. Replace unsupported Pro Max and Air fixed-price/current-stock claims with availability enquiries; clarify that catalogue colours are examples rather than confirmed stock. |

## Verification evidence

- All 49 original catalogue WebP files still match their recorded checksums.
  No bitmap file is modified by this change.
- Stock names, prices and product-specific WhatsApp destinations on all four
  inventory pages are identical to the published version. The dedicated
  iPhone catalogue corrections are separate from those inventory rows.
- Used-photo reference notices and unconfirmed-colour notices remain visible.
- Forms reject empty model/issue selections and generate the correct store
  WhatsApp destination when filled. Homepage booking rejects a missing time
  slot and generates a valid enquiry after selection; the pickup minimum-date
  restriction is retained. `window.open` was intercepted and analytics disabled
  for these interaction checks: no messages or bookings were sent.
- Keyboard tests verify forward/reverse Tab containment, Escape dismissal and
  focus restoration, including mobile menu closure on English and Arabic pages.
- Source CSS/JS and their new content-hashed assets are byte-identical. All
  hashes match their filenames. The two shared scripts are referenced on 148
  HTML pages; 142 of those pages change only those script references. Actual
  content/framing edits are confined to the six English/Arabic catalogue pages.
- Owner-experience, iPhone 18 launch, contact number, manual-hours boundary,
  legacy URL register and page QA checks pass. All 131 sitemap targets remain
  present and indexable; the six content-edited catalogue sitemap dates are
  2026-12-12. Other pages retain their existing dates.
- The merchant feed remains at 17 items; the 79 pending priced listings are not
  reintroduced with uncertain photos. The 46 used-photo placeholders remain
  deliberate content gaps, rather than broken image requests.

Structured results are in `summary.json` and `internal-links.json` beside this
report. Browser screenshots and detailed runtime evidence are in ignored
`output/playwright/`, including `samsung-before.png`, `samsung-after.png`,
`all-catalogue-frames.png`, and the live/local audit subdirectories.

## Scope and limits

Browser checks used Playwright Chromium with mobile emulation on Windows, not a
physical iPhone or Safari session. External WhatsApp conversations and checkout
were not completed. HTTP success, parsed schema and clean runtime checks do not
prove every possible browser or business workflow is error-free.

Future stock updates should also reconcile any prices displayed on the dedicated
iPhone catalogue with the main inventory; those landing-page paragraphs are
maintained separately from the stock importer.
