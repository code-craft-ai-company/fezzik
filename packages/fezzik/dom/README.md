# fezzik.dom

The document as scripts see it, with no script language in it: nodes are numbers (-1 is none), data are plain values,
callbacks are interfaces. The tree is `loup.html.tree`'s `HtmlTree`, in `Document.tree`. Offsets in text are UTF-16 code
units; `fezzik.dom.syntax` converts them (`unitOfPoint`, `pointOfUnit`). What only the embedder can do comes back as data.

    let doc = Document(url);
    let forms = formsFor(edits: doc);
    let events = Events(doc, forms);
    let editor = editorFor(edits: events, view);       # view: View, PlainView(doc) without layout
    let input = InputHandler(events, editor, view);
    let parser = DocumentParser(doc, 0);               # feed, run until PARSE_SCRIPT, run it, endScript, run …

| Module | What it has |
|---|---|
| `document` | `Document`: `createElement`…, `insert`/`append`/`remove`/`replace`/`clone`/`importFrom`/`normalize`, attributes, text, `elementById`, `innerHtml`/`setInnerHtml`/`insertAdjacentHtml`, `attachShadow`/`assignedNodes`/`flatChildren`, `flatTree` (`fezzik.base.flat`: what is shown, for style and layout), live ranges and iterators, `version`, `structure`, `takeChanges`, `setState` (S_*), `sweep(held)`. Failures are `Err(DomProblem)` with the DOMException's name. `DomHook` hears of every change |
| `parser` | `DocumentParser`: `feed`, `finish`, `write` (document.write), `run(most)`, `script`, `endScript`; `parsePage` |
| `events` | `Event`, `EventDetail`, `Listener`; `Events`: `add`, `remove`, `setHandler`, `newTarget`, `dispatch`, `fire`, `fireLater`/`runTask`, `click`, `submit`, `reset`, `reportValidity`, popovers, dialogs, `takeActions` (`DefaultAction`) |
| `forms` | `Forms`: `value`/`setValue`, `isChecked`, `options`, `selection`, `validity` (V_*), `elements`, `dataSet`, `actionOf`, `submission`; `encodeUrlForm`, `encodeMultipart` |
| `input` | `InputHandler`: `mouse`, `wheel`, `key`, `compose`/`commitText`, `focus`, `moveFocus`, `capture`, `chooseOption`, `setPicked`, `fixUp`, `takeActions` (use this one, not that of `Events`) |
| `editing`, `selection` | `Editor`: `insertText`, `delete`, `insertBreak`, `move`, `undo`, `copy`, `paste`, `exec` (execCommand), `stateOf`; `Selection`; `Caret` |
| `ranges`, `traverse` | the Range methods on `Document.newRange` numbers; `TreeWalker`, `NodeIterator`, `NodeFilter` |
| `collections`, `text` | `Collection` (live, LIST_*), token lists, `dataset`; `innerText`, `setInnerText` |
| `custom` | `customElementsFor`: `define`, `takeReactions`, `startUpgrade`, `endUpgrade` |
| `observers` | `mutationObserversFor` (`observe`, `notify`), `ResizeObservers`, `IntersectionObservers` (`Geometry`), `SlotWatch` |
| `matching` | `LiveMatch(doc, forms, scope)`: `MatchContext` of `fezzik.css.selector` (`match` is a reserved word) |
| `view` | `View`: what is asked of style and layout; `Place`, `Box`, `PlainView` |

After every script or input: run custom element reactions, `notify` the mutation observers, `input.fixUp()`, `runTask` until
false, then `takeActions()`. Now and then `doc.sweep(nodes)` with the nodes that scripts hold and every `held()` list, and
give what it returns to each `forget`. `doc.close()` when the document is done with.

## Not yet

form data in other encodings than UTF-8; touch events and drag and drop after `dragstart`;
tabindex scopes of shadow trees; form-associated custom elements in `Forms`; the goal column of up and down; tables in
editing; `patternMismatch` needs a `PatternMatcher` from the engine.

## Sources

The DOM, HTML, UI Events, Pointer Events and Input Events standards. `tokenizer` and `parser` are copies of Loup's `loup.html`,
changed to stop at scripts and take input in pieces. Ladybird's `Libraries/LibWeb` was read as a guide.
