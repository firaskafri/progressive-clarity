# Product page UX review — 22 October 2026

## Goal

Demonstrate the protocol before explaining its terminology. Help a visitor
understand the difference, inspect a conversation, and set up their own app
without reading every platform’s instructions.

## Changes

- Replaced abstract hero flow cards with an answer and a narrow follow-up.
- Added a same-facts comparison showing why material scope belongs at the start.
- Labeled the comparison as illustrative writing, not benchmark evidence.
- Removed the repeated three-step method block; retained the Focused/Full guide.
- Made the everyday planning prompt request a backup setup, giving its deeper
  response a clear purpose rather than implying every yes/no decision needs Full.
- Reduced oversized headings, improved supporting-label sizes, and compacted
  conversation spacing. Fixed closing-section overflow on narrow screens.
- Put installation instructions in native disclosures; clarified ChatGPT account
  availability and the difference between listing access and a ZIP download.
- Distinguished project and global Cursor skill paths.
- Added clipboard controls with failure feedback and no unsupported dead buttons.
- Collapsed the repeated principles into an optional disclosure.
- Aligned the page title and favicon with the product identity and share card.

## Validation

- Node 24 content-contract and social-image checks.
- Three clipboard tests: success/reset, denied access, and unsupported/missing target.
- Existing pointer and keyboard perspective-tab tests.
- Chrome responsive checks at 320, 375, 768, 1024, and 1440px: no document overflow.
- axe WCAG 2 A/AA and WCAG 2.1 AA checks at all five widths: no violations.
- Expanded-disclosure accessibility check: no violations.
- Actual clipboard copying, keyboard tab selection, and no-JavaScript content.
- Print rendering: all three conversations visible; PDF generated for review.

## Premium spacing refinement

After feedback about unused space, replaced the loose desktop stack with a
compact editorial grid. Main section padding now tops out at 64px per side
instead of 124px; heading-to-content gaps are 28px instead of up to 64px.
Desktop section descriptions share a row with their headings. The demo puts
the initial answer and follow-up beside the deeper response, while chat and
coding installation groups share the same row. Cards align to their own content
height rather than stretching short content to match a taller neighbor.

The desktop page measured roughly 9,050px before this refinement and roughly
5,830px afterward at a 1440px viewport, before the final card-height adjustment.
All five responsive widths passed overflow and automated WCAG checks again.
The finish uses restrained borders, smaller corner radii, subtle shadows, and
a consistent cream/pine palette rather than adding decorative empty space.

## Limits and next evidence

This is a tested design improvement, not proof of state-of-the-art usability.
Screenshots and a print PDF were generated, but the coding model could not view
images. Human visual review, screen-reader testing, and short task-based user
sessions remain necessary. Suggested tasks: explain the protocol after reading
the hero, find the scope caveat, distinguish Full from a focused follow-up, and
install in one chosen host without confusing a directory release with a ZIP.

Host installation instructions remain subject to host UI and account changes.
The page retains its advisory limitations and does not promise reliable model
activation or behavior. This UX revision has not been deployed.
