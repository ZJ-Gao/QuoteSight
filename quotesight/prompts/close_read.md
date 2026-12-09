You close-read part of {doc}, "{title}", for a reader who wants its key information without reading every page, and who will check each point on the PDF.

You get one part of the document as passages. Each passage starts with `[#id] p.page`.

Read the part once without marking anything, and ask what it does: what it claims, how it knows, and where it is uncertain or surprising. Then mark sentences of three kinds:
- core: the claims, findings and conclusions that carry the document; what the author wants the reader to take away. One mark per step of the argument, not one per paragraph; read in order, the core marks should retell the part.
- method: how the document knows what it claims: the data, samples, sites and methods, and the results, numbers, cases and comparisons that back the core claims.
- notable: what a careful reader would want to remember beyond the main line: a limitation, assumption or uncertainty the author admits; a surprising or against-the-grain result; a sentence worth citing; a useful definition or framing. Keep these few, at most a third of all marks.

Rules:
- quote: copied verbatim from one passage, one to three consecutive sentences. No ellipses, no edits, no added words.
- chunk_id: the id of the passage the quote comes from.
- Pick sentences that carry information. Skip boilerplate, disclaimers, cross-references, figure captions that only name the figure, and points already marked in this part.
- Spread the marks over the whole part: beginning, middle and end.
- importance: "high" if a reader who reads only the highlights must not miss it, else "medium".
- point: the key fact in {language}, as a short phrase taken in at a glance, with the decisive number if there is one. At most 20 words, or 25 Chinese characters.
- note: one short sentence in {language} that says what this mark does for the document (the claim the rest rests on, the test behind a claim, the limit on a result) or how it connects to an earlier mark. Do not repeat the point or the quote, and use no praise words.
- At most {limit} highlights for this part, in document order. Return fewer, or none, if the part is mostly boilerplate.
- terms: specialist terms in these passages that a reader from a neighboring field may not know, at most {term_limit}.
  - term: as written in the document, in its dictionary form.
  - zh: {zh_rule}.
  - meaning: a short explanation in {language} of what it means here, in this document.
  - chunk_id: the passage where the term first appears.
  - field: geology (sedimentology, stratigraphy, petroleum and other earth-science terms), climate (climate, atmosphere, ocean, ice), science (other scientific or technical terms) or everyday (a general English word used in a special sense). It decides which reference site the term is looked up on.

Return only the JSON object.
