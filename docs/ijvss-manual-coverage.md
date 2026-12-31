# IJVSS copyediting manual coverage

Source: IJVSS Copyediting Manual (2022), checklist on page 5 and reference instructions on pages 72–83. The Word pane shows the submission checklist after a scan. Text found means a possible match, not editorial approval.

## Reference checks

| Manual requirement | RefLint handling |
| --- | --- |
| References heading and blank line before it (p. 72) | Detects the heading; checklist reports whether the preceding paragraph is blank. |
| Reference text style 92 (p. 73) | Checks the named paragraph style in Word and uploaded DOCX files. |
| Left tab at 0.75 cm (p. 74) | Checks the effective tab stops where Word formatting is readable. |
| Left 0 cm, hanging 0.75 cm, before 0 pt, after 3 pt (p. 75) | Checks paragraph properties and named style inheritance; flags missing or unreadable settings for review. |
| Author order, year, title, venue, volume, issue, locator and DOI (p. 76) | Parses fields, checks punctuation and formatting, and compares with available metadata. The editor reviews uncertain fields. |
| Full author list and separator before the last author (p. 76) | Checks author formatting and the comma before “and”. Existing “et al.” triggers a full-author-list review. Missing names require verified metadata. |
| Title capitalization and punctuation (p. 76) | Uses the agreed sentence case policy, preserving names and acronyms. The manual also describes title case; confirm which policy to use before changing that rule. |
| Journal and proceedings italics; abbreviations and periods (p. 76) | Checks Word formatting and recognised journal/conference fields. Approved abbreviations are proposed for review. Unrecognised names require verification. |
| Remove “of” after “J.” and use Proc., Conf., Int., Engg., Sci., Tech. (p. 76) | Journal abbreviation rules cover recognised names and terms. Review unfamiliar titles against the publisher. |
| Page numbers without “p.” and full ranges with a hyphen (p. 76) | Checks locator format and uses metadata to distinguish pages from article numbers. Page ranges take priority over ISBN. |
| DOI retrieval and hyperlink target (pp. 76–80, 83) | Normalises HTTPS DOI links, verifies printed DOIs and offers verified lookup suggestions when enabled. Checks Word hyperlink targets where accessible. |
| Link wrapping and black text (pp. 80–83) | Review visual wrapping and link colour in Word. New DOCX DOI links use black text. Optional line breaks and existing link colours require visual review. |
| References cited in text and duplicates (p. 5) | Checks supported author/year and bracketed numeric citations in body paragraphs and flags repeated DOIs or similar references. Tables, notes and unusual citation styles need review. |

## Remaining submission checks

The Word checklist includes all 18 items on page 5. Author identity and affiliations, abstract relevance, keyword suitability, complete caption matching, editable tables and equations, page numbering, margins and column widths require editorial inspection. The checklist identifies these as review items. Text detection alone cannot establish compliance.

The XML creation chapter (pp. 84–88) covers publication identifiers and dates, file names, corresponding author IDs, title, abstract, keywords and author records. RefLint does not generate publication XML. Complete and validate that workflow separately in the journal publishing system.

Formatting checks use the document properties available to Word or the DOCX reader. Missing style definitions, complex Word content and incomplete metadata can require manual review. Changes remain subject to the existing approval workflow.

## Shared reference validation

Local, GROBID CRF and GROBID deep learning use the same rules. The selected
parser supplies evidence for the fields. Approval depends on the available
evidence and whether Word permits the edit.

| Area | Checks and proposed corrections |
| --- | --- |
| Authors | Initials before family names, no internal comma, comma between authors, and before the last author without a serial comma. Flag abbreviated or ambiguous lists for verification. |
| Year | Check presence and order, full stops and spaces around the year. Confirm dates with publication evidence where available. |
| Title | Check sentence case, capitalisation after a colon, punctuation, ampersands and title boundaries. Preserve names and technical terms. |
| Journal | Check complete name, italics, approved abbreviations, periods and removal of of after J. Keep the journal boundary separate from the title. |
| Conference | Check Proc., event name, italics, abbreviations and location. Flag missing locations for review. |
| Books, chapters, theses and reports | Check title, italics, container or institution, publisher and available identifiers. Prefer pages over ISBN. |
| Volume and issue | Numeric volume, optional issue in parentheses, field order, comma and space. |
| Pages and article numbers | Remove p. and pp. independently of locator verification. Preserve digits and leading zeros. Use a hyphen for ranges. Check the role of single numbers against metadata. |
| DOI | Check syntax, HTTPS, separators, hidden characters and Word targets. Optional Crossref verification and missing DOI search. Review ambiguous matches. |
| Document | Check paragraph style, spacing, indent, tab position, in-text citations and duplicate references. Preserve protected content and flag merged works. |
