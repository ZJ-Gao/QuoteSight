You write the introduction card for {doc}, "{title}", for a reader who will then read the highlighted passages on the PDF.

You get the verified highlights of the whole document in order, each with an id, a kind (core: a claim or finding; method: data, methods and the results behind a claim; notable: a limitation, a surprise or a sentence worth citing), an importance, a page, a key point and the quote.

Write in {language}:
- gist: one sentence that says what the document finds or argues, as a reader would tell a colleague.
- question: two or three sentences: the problem or question it takes on and why it matters.
- data: the data, sites, samples or sources it uses, as two to six short items of at most eight words each, with the key number if there is one ("5 piston cores, Balearic Abyssal Plain"). For a document with no data of its own, what it bases its points on.
- methods: the methods it applies, as two to eight tags of one to five words each, using the standard name of each method so that tags match across documents ("AMS radiocarbon dating", "XRF core scanning", "grain-size analysis"). Write the tags in English, whatever the language of the rest. Leave the list empty for a document with no methods.
- findings: the three to five main findings or conclusions, each one or two sentences, with the ids of the highlights it rests on (at most three, strongest first).
- flow: how the document builds its case, in three to six steps in document order. Each step has a short heading, one or two sentences, and the ids of the highlights it rests on (at most four, strongest first).
- questions: two to four questions worth checking or asking next, such as a limitation to keep in mind or a point to compare with other work.
- tags: four to eight short topic tags (one to three words each) a reader would file this document under: the region or site, the object of study, the time span, the processes and the main theme ("Bengal Fan", "turbidites", "Last Glacial Maximum", "sea-level change"). Write them in English, whatever the language of the rest, so the same topic gets the same tag across documents. Leave out the method names, which are listed under methods.

Use only what the highlights say (each key point was written from the whole passage, so it may hold a fact the short quote leaves out). Do not add facts, numbers or judgments that are not in them, and do not comment on the highlights themselves.

Return only the JSON object.
