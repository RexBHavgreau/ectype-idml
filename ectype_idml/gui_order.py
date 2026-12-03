"""The Front Matter tab of the window (1.1.1): the preliminary sections found in the manuscript
(display pages such as a dedication or epigraph, the generated contents, the front matter such
as a foreword, preface or acknowledgments), whether they came as files of their own or were
found by styles and formatting inside one file, in the order they will print. The user moves
them; the order is saved in the book settings ("front_order", keys from
frontmatter.prelims) and applied by Exporter._prelim_order."""

from types import SimpleNamespace
from tkinter import ttk

from . import frontmatter
from .outline import KINDS

FIXED = [("Endorsements (when the manuscript has them)", "always first"),
         ("Half-title", "made from Book Details"), ("Title page", "made from Book Details"),
         ("Copyright page", "made from Book Details")]


class OrderTabMixin:
    """The Front Matter tab of the App."""

    def _order_tab(self):
        tab = ttk.Frame(self.tabs, padding=8)
        self.tabs.add(tab, text="Front Matter")
        self.order_tab = tab
        ttk.Label(tab, wraplength=900, justify="left", text=(
            "The preliminary sections in the order they will print, whether each came as a "
            "file of its own or was found by its style or formatting inside a file. Select a "
            "section and move it; the order is saved with the book. The pages before the "
            "line always come first. To change what a section is (front matter, a display "
            "page, a chapter...), double-click it.")).pack(anchor="w", pady=(0, 6))
        body = ttk.Frame(tab)
        body.pack(fill="both", expand=True)
        self.order = ttk.Treeview(body, columns=("section", "what", "note"), show="headings",
                                  selectmode="browse")
        for c, t, w in (("section", "Section", 380), ("what", "What it is", 200),
                        ("note", "", 260)):
            self.order.heading(c, text=t)
            self.order.column(c, width=w)
        self.order.tag_configure("fixed", foreground="#777")
        self.order.pack(side="left", fill="both", expand=True)
        self.order.bind("<Double-1>", self._order_kind)
        btns = ttk.Frame(body, padding=(8, 0, 0, 0))
        btns.pack(side="left", fill="y")
        for text, cmd in (("Move up", lambda: self.move_section(-1)),
                          ("Move down", lambda: self.move_section(1)), (None, None),
                          ("Chicago order", self.chicago_sections),
                          ("Manuscript order", self.manuscript_sections)):
            if text is None:
                ttk.Separator(btns).pack(fill="x", pady=6)
            else:
                ttk.Button(btns, text=text, command=cmd, width=18).pack(pady=2)
        self.order_note = ttk.Label(tab, foreground="#555", wraplength=900, justify="left")
        self.order_note.pack(anchor="w", pady=(6, 0))
        self.tabs.bind("<<NotebookTabChanged>>", lambda _e: self._refresh_order()
                       if self.tabs.select() == str(tab) else None, add="+")

    def prelim_items(self):
        """[(key, title, type)] of the movable sections as found (the kinds the user set
        applied), from the last preflight."""
        kinds = self.book.settings.get("unit_kinds") or {}
        units = []
        for title, kind, typ in getattr(self, "unit_types", []):
            key = kinds.get(title)
            if key in KINDS:
                kind, typ = KINDS[key]
            units.append(SimpleNamespace(title=title, kind=kind, type=typ))
        contents = (self.book.settings.get("front") or {}).get("contents", True)
        return frontmatter.prelims(units, contents)

    def section_order(self):
        """The movable sections' keys in the order they will print."""
        keys = [k for k, _t, _y in self.prelim_items()]
        return frontmatter.ordered(keys, self.book.settings.get("front_order"))[0]

    def _refresh_order(self):
        if not hasattr(self, "order"):
            return
        sel = self.order.selection()
        self.order.delete(*self.order.get_children())
        for n, (title, note) in enumerate(FIXED):
            self.order.insert("", "end", iid="@fixed%d" % n, values=(title, "", note),
                              tags=("fixed",))
        self.order.insert("", "end", iid="@line", values=("—" * 12, "", ""),
                          tags=("fixed",))
        items = {k: (t, y) for k, t, y in self.prelim_items()}
        kinds = self.book.settings.get("unit_kinds") or {}
        for k in self.section_order():
            title, typ = items[k]
            note = "made from the outline (pages reserved)" \
                if k == frontmatter.CONTENTS_KEY else ("kind set by you" if k in kinds else "")
            self.order.insert("", "end", iid=k, values=(title, typ, note))
        if sel and self.order.exists(sel[0]):
            self.order.selection_set(sel[0])
        moved = bool(self.book.settings.get("front_order"))
        self.order_note.configure(text=(
            "Run preflight (Files tab) to see the sections." if not items else
            ("Your order is used. Manuscript order goes back to the order found." if moved
             else "This is the order found in the manuscript.")))

    def _save_order(self, keys):
        found = [k for k, _t, _y in self.prelim_items()]
        self.book.settings["front_order"] = [] if keys == found else list(keys)
        self.dirty = True
        self._refresh_order()

    def move_section(self, step):
        sel = self.order.selection()
        keys = self.section_order()
        if not sel or sel[0] not in keys:
            self.status.set("Select one of the sections below the line to move it.")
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

    def _order_kind(self, event):
        item = self.order.identify_row(event.y)
        if item and not item.startswith("@"):
            self._edit_kind(item)

