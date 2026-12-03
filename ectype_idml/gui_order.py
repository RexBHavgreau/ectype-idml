"""The Sections tab of the window (1.2.0): every section of the book in the order it will print,
with a text viewer, so the user can check that the manuscript's parts were identified
rightly (each paragraph shown with the book style it gets, or why it is left out).

- The preliminary sections (display pages such as a dedication or epigraph, the generated
  contents, front matter such as a foreword or preface), whether they came as files of their
  own or were found by styles and formatting inside one file, can be moved; the order is saved
  in the book settings ("front_order", keys from frontmatter.prelims) and applied by
  Exporter._prelim_order. The text after them keeps the manuscript's order (the Files tab
  orders files).
- Each section's page numbering can be chosen (book settings "page_numbers",
  frontmatter.NUMBERING), applied by PaginationMixin._number_plan.
- Double-clicking a manuscript section changes what it is (Running Heads' kind chooser)."""

import tkinter as tk
from types import SimpleNamespace
from tkinter import ttk

from . import frontmatter
from .gui_forms import TITLE
from .outline import KIND_LABELS, KINDS, kind_key
from .preflight import section_text

GENERATED = [(frontmatter.HALF_TITLE_KEY, "Half-title", "display", "half title"),
             (frontmatter.TITLE_KEY, "Title page", "display", "title page"),
             (frontmatter.COPYRIGHT_KEY, "Copyright page", "display", "copyright")]
LINE = "—" * 10


class OrderTabMixin:
    """The Sections tab of the App."""

    def _order_tab(self):
        tab = ttk.Frame(self.tabs, padding=8)
        self.tabs.add(tab, text="Sections")
        self.order_tab = tab
        ttk.Label(tab, wraplength=1000, justify="left", text=(
            "Every section in the order it will print. Select one to read its text on the "
            "right, each paragraph with the book style it gets, to check that the manuscript "
            "was read rightly. The sections between the lines (dedication, contents, preface "
            "...) can be moved; the order is saved with the book. Double-click a section to "
            "change what it is, or its Page numbers to number it differently.")).pack(
            anchor="w", pady=(0, 6))
        panes = ttk.PanedWindow(tab, orient="horizontal")
        panes.pack(fill="both", expand=True)
        left = ttk.Frame(panes)
        panes.add(left, weight=3)
        self.order = ttk.Treeview(left, columns=("section", "what", "numbers"),
                                  show="headings", selectmode="browse")
        for c, t, w in (("section", "Section", 240), ("what", "What it is", 120),
                        ("numbers", "Page numbers", 200)):
            self.order.heading(c, text=t)
            self.order.column(c, width=w)
        self.order.tag_configure("fixed", foreground="#666")
        self.order.tag_configure("line", foreground="#999")
        scroll = ttk.Scrollbar(left, orient="vertical", command=self.order.yview)
        self.order.configure(yscrollcommand=scroll.set)
        self.order.pack(side="left", fill="both", expand=True)
        scroll.pack(side="left", fill="y")
        self.order.bind("<Double-1>", self._order_double)
        self.order.bind("<<TreeviewSelect>>", lambda _e: self._show_section())
        btns = ttk.Frame(left, padding=(8, 0, 0, 0))
        btns.pack(side="left", fill="y")
        for text, cmd in (("Move up", lambda: self.move_section(-1)),
                          ("Move down", lambda: self.move_section(1)), (None, None),
                          ("Chicago order", self.chicago_sections),
                          ("Manuscript order", self.manuscript_sections), (None, None),
                          ("Page numbers...", self.numbering_dialog)):
            if text is None:
                ttk.Separator(btns).pack(fill="x", pady=6)
            else:
                ttk.Button(btns, text=text, command=cmd, width=16).pack(pady=2)
        right = ttk.Frame(panes)
        panes.add(right, weight=2)
        self.section_view = tk.Text(right, wrap="word", width=48, relief="solid",
                                    font="TkTextFont",
                                    borderwidth=1, padx=8, pady=6, cursor="arrow")
        vscroll = ttk.Scrollbar(right, orient="vertical", command=self.section_view.yview)
        self.section_view.configure(yscrollcommand=vscroll.set)
        self.section_view.pack(side="left", fill="both", expand=True)
        vscroll.pack(side="left", fill="y")
        self.section_view.tag_configure("label", foreground="#2b5d8a",
                                        font=("TkDefaultFont", 8, "bold"))
        self.section_view.tag_configure("note", foreground="#666")
        self.section_view.tag_configure("text", lmargin1=12, lmargin2=12, spacing3=6)
        self.section_view.configure(state="disabled")
        self.order_note = ttk.Label(tab, foreground="#555", wraplength=1000, justify="left")
        self.order_note.pack(anchor="w", pady=(6, 0))
        self.tabs.bind("<<NotebookTabChanged>>", lambda _e: self._refresh_order()
                       if self.tabs.select() == str(tab) else None, add="+")
        self.row_info = {}

    # ---- the sections ----

    def _units_now(self):
        """The last preflight's units with the kinds the user set applied: [(unit, kind,
        type)]."""
        kinds = self.book.settings.get("unit_kinds") or {}
        outline = self.report.outline if self.report and self.report.outline else None
        out = []
        for u in outline.units if outline else []:
            kind, typ = u.kind, u.type
            key = kinds.get(u.title)
            if key in KINDS and key != kind_key(u):
                kind, typ = KINDS[key]
            out.append((u, kind, typ))
        return out

    def prelim_items(self):
        """[(key, title, type)] of the movable sections, as found."""
        units = [SimpleNamespace(title=u.title, kind=k, type=t) for u, k, t in self._units_now()]
        contents = (self.book.settings.get("front") or {}).get("contents", True)
        return frontmatter.prelims(units, contents)

    def section_order(self):
        """The movable sections' keys in the order they will print."""
        keys = [k for k, _t, _y in self.prelim_items()]
        return frontmatter.ordered(keys, self.book.settings.get("front_order"))[0]

    def _numbers_label(self, key, kind, typ):
        choice = (self.book.settings.get("page_numbers") or {}).get(key, "auto")
        if choice == "auto":
            return "%s (usual)" % frontmatter.NUMBERING_SHORT[
                frontmatter.auto_numbering(kind, typ)].capitalize()
        return frontmatter.NUMBERING_SHORT.get(choice, choice).capitalize()

    def _refresh_order(self):
        if not hasattr(self, "order"):
            return
        sel = self.order.selection()
        self.order.delete(*self.order.get_children())
        self.row_info = {}
        units = self._units_now()
        front = self.book.settings.get("front") or {}

        def add(iid, title, what, kind, typ, key, tags=(), unit=None):
            self.order.insert("", "end", iid=iid, tags=tags, values=(
                title, what, self._numbers_label(key, kind, typ) if key else ""))
            self.row_info[iid] = SimpleNamespace(key=key, kind=kind, type=typ, unit=unit,
                                                 title=title)
        for n, (u, kind, typ) in enumerate(units):
            if typ == "endorsements":
                add("u%d" % n, u.title, "endorsements", kind, typ, u.title, ("fixed",), u)
        for key, title, kind, typ in GENERATED:
            if key == frontmatter.HALF_TITLE_KEY and not front.get("half_title", True):
                continue
            add(key, title, "made", kind, typ, key, ("fixed",))
        self.order.insert("", "end", iid="@line1", values=(LINE, "", ""), tags=("line",))
        items = {k: (t, y) for k, t, y in self.prelim_items()}
        by_title = {u.title: (u, kind, typ) for u, kind, typ in reversed(units)}
        for k in self.section_order():
            title, typ = items[k]
            if k == frontmatter.CONTENTS_KEY:
                add(k, title, "contents (made)", "front", "contents", k)
            else:
                u, kind, typ = by_title[k]
                add(k, title, typ, kind, typ, k, unit=u)
        self.order.insert("", "end", iid="@line2", values=(LINE, "", ""), tags=("line",))
        placed = set(items) | {u.title for u, _k, t in units if t == "endorsements"}
        replaced = []
        for n, (u, kind, typ) in enumerate(units):
            if u.title in placed:
                continue
            if kind == "display" and typ in ("title page", "opening", "copyright") or \
                    typ == "contents":
                replaced.append((n, u, kind, typ))
            else:
                add("u%d" % n, u.title, KIND_LABELS.get(kind_key(SimpleNamespace(
                    kind=kind, type=typ)), typ), kind, typ, u.title, (), u)
        for n, u, kind, typ in replaced:
            # Read for their details, then made anew: listed so their text can be checked.
            add("u%d" % n, u.title, "replaced: " + typ, kind, typ, None, ("fixed",), u)
        if sel and self.order.exists(sel[0]):
            self.order.selection_set(sel[0])
        moved = bool(self.book.settings.get("front_order"))
        self.order_note.configure(text=(
            "Run preflight (Files tab) to see the sections." if not units else
            "Replaced sections (the manuscript's own title, copyright or contents pages) are "
            "read for their details, then made anew. " +
            ("Your order is used for the sections between the lines." if moved else
             "The sections between the lines are in the order found in the manuscript.")))

    # ---- the viewer ----

    def _show_section(self):
        sel = self.order.selection()
        info = self.row_info.get(sel[0]) if sel else None
        view = self.section_view
        view.configure(state="normal")
        view.delete("1.0", "end")
        for label, text in self.section_lines(info) if info else []:
            if label:
                view.insert("end", label + "\n", "label")
            view.insert("end", text + "\n", "note" if label is None else "text")
        view.configure(state="disabled")

    def section_lines(self, info):
        """[(label, text)] for the viewer: the manuscript's paragraphs with their styles, or
        the text the export makes for a generated page (label None: a note)."""
        if info.unit is not None:
            lines = section_text(self.report, info.unit)
            if info.type in ("title page", "opening", "copyright"):
                lines = [(None, "Read for Book Details; the book gets a page made from them.")] \
                    + lines
            return lines or [(None, "No text read for this section.")]
        lang = self.profile["front_matter"].get("language", "en")
        outline = self.report.outline if self.report else None
        if outline is None:
            return [(None, "Run preflight to see this page.")]
        book, _notes = frontmatter.book_info(outline, self.book.settings.get("front"), lang)
        if info.key == frontmatter.CONTENTS_KEY:
            depth = self.profile["front_matter"].get("contents_depth", "chapters")
            entries = frontmatter.contents_entries(outline, depth)
            return [(None, "Pages are reserved; place the contents from the Contents style in "
                           "the layout program. Its entries:")] + [
                ("Contents %d" % level, title) for level, title in entries]
        if info.key == frontmatter.COPYRIGHT_KEY:
            return [("Copyright", line) for line in frontmatter.copyright_text(
                book, lang, self.profile.get("notices")) if line.strip()]
        make = frontmatter.half_title if info.key == frontmatter.HALF_TITLE_KEY else \
            frontmatter.title_page
        return [(p.style, "".join(r.text for r in p.runs)) for p in make(book, lang)
                if "".join(r.text for r in p.runs).strip()]

    # ---- moving ----

    def _save_order(self, keys):
        found = [k for k, _t, _y in self.prelim_items()]
        self.book.settings["front_order"] = [] if keys == found else list(keys)
        self.dirty = True
        self._refresh_order()

    def move_section(self, step):
        sel = self.order.selection()
        keys = self.section_order()
        if not sel or sel[0] not in keys:
            self.status.set("Select one of the sections between the lines to move it.")
            return
        i = keys.index(sel[0])
        j = i + step
        if not 0 <= j < len(keys):
            return
        keys[i], keys[j] = keys[j], keys[i]
        self._save_order(keys)
        self.order.selection_set(sel[0])
        self.order.see(sel[0])

    def chicago_sections(self):
        self._save_order(frontmatter.chicago_order(self.prelim_items()))
        self.status.set("Front matter in Chicago's order (CMOS 1.4).")

    def manuscript_sections(self):
        self._save_order([k for k, _t, _y in self.prelim_items()])
        self.status.set("Front matter in the order found in the manuscript.")

    # ---- page numbers and kinds ----

    def set_numbering(self, key, choice):
        numbers = self.book.settings.setdefault("page_numbers", {})
        if choice == "auto":
            numbers.pop(key, None)
        else:
            numbers[key] = choice
        self.dirty = True
        self._refresh_order()

    def numbering_dialog(self, iid=None):
        sel = self.order.selection()
        iid = iid or (sel[0] if sel else None)
        info = self.row_info.get(iid)
        if info is None or not info.key:
            self.status.set("Select a section to number it differently (replaced sections "
                            "have no pages of their own).")
            return None
        dlg = tk.Toplevel(self.root)
        dlg.title("Page numbers")
        dlg.transient(self.root)
        now = (self.book.settings.get("page_numbers") or {}).get(info.key, "auto")
        var = tk.StringVar(value=now)
        ttk.Label(dlg, text="Page numbers for “%s”:" % info.title[:60]).pack(
            anchor="w", padx=10, pady=(10, 4))
        for key, label in frontmatter.NUMBERING.items():
            if key == "auto":
                label = "%s (%s)" % (label, frontmatter.NUMBERING[frontmatter.auto_numbering(
                    info.kind, info.type)].lower())
            ttk.Radiobutton(dlg, text=label, value=key, variable=var).pack(anchor="w", padx=16)
        ttk.Label(dlg, foreground="#555", wraplength=380, justify="left", text=(
            "Not counted: the pages have a numbering of their own, printed nowhere, and the "
            "book's numbering goes on after them as if they weren't there (usual for "
            "endorsements). Counted, number not printed: as display pages (half-title, title, "
            "dedication).")).pack(anchor="w", padx=10, pady=(6, 0))

        def ok():
            self.set_numbering(info.key, var.get())
            dlg.destroy()
        row = ttk.Frame(dlg)
        row.pack(anchor="e", padx=10, pady=10)
        ttk.Button(row, text="OK", command=ok).pack(side="left", padx=4)
        ttk.Button(row, text="Cancel", command=dlg.destroy).pack(side="left")
        dlg.bind("<Escape>", lambda _e: dlg.destroy())
        self.numbers_dialog = dlg
        return dlg

    def _order_double(self, event):
        item = self.order.identify_row(event.y)
        info = self.row_info.get(item)
        if info is None:
            return
        if self.order.identify_column(event.x) == "#3":
            self.numbering_dialog(item)
        elif info.unit is not None:
            self._edit_kind(info.unit.title)
        else:
            self.status.set("%s is made by %s; its details are in Book Details." % (
                info.title, TITLE))
