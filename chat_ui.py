import argparse
import json
from pathlib import Path
import re
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk


DATA_FILE = Path("all_pages_data.json")

STOP_WORDS = {
    "the", "and", "for", "with", "from", "that", "this", "what", "your", "have", "about",
    "into", "will", "when", "where", "which", "were", "been", "them", "they", "you", "all",
    "are", "was", "can", "how", "why", "who", "whom", "their", "his", "her", "its", "our",
    "info", "information", "page", "pages", "section", "site", "website", "tell", "show", "give",
}


class WebsiteQA:
    def __init__(self, data_path: Path):
        if not data_path.exists():
            raise FileNotFoundError(f"Data file not found: {data_path}")

        with data_path.open("r", encoding="utf-8") as file:
            self.pages = json.load(file)

        if not isinstance(self.pages, list):
            raise ValueError("JSON data must be a list of page objects")

    @staticmethod
    def _normalize(text: str) -> str:
        return re.sub(r"\s+", " ", text.lower()).strip()

    @staticmethod
    def _tokenize(text: str) -> set:
        words = re.findall(r"[a-zA-Z0-9]+", text.lower())
        return {w for w in words if len(w) > 2 and w not in STOP_WORDS}

    def _best_page_matches(self, query: str, top_n: int = 3):
        query_tokens = self._tokenize(query)
        scored = []

        for page in self.pages:
            title = page.get("title", "")
            url = page.get("url", "")
            headings = page.get("headings", [])

            combined = " ".join([title, url, " ".join(headings)])
            combined_tokens = self._tokenize(combined)
            overlap = len(query_tokens & combined_tokens)

            if overlap > 0:
                scored.append((overlap, page))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scored[:top_n]]

    def _best_heading_match(self, query: str, page: dict):
        query_norm = self._normalize(query)
        query_tokens = self._tokenize(query)

        best_heading = None
        best_score = -1

        for heading in page.get("headings", []):
            heading_norm = self._normalize(heading)
            heading_tokens = self._tokenize(heading)

            score = 0
            if heading_norm in query_norm or query_norm in heading_norm:
                score += 10
            score += len(query_tokens & heading_tokens)

            if score > best_score:
                best_score = score
                best_heading = heading

        return best_heading, best_score

    def _best_paragraphs(self, query: str, page: dict, top_n: int = 4):
        query_tokens = self._tokenize(query)
        scored = []

        for paragraph in page.get("paragraphs", []):
            p_tokens = self._tokenize(paragraph)
            overlap = len(query_tokens & p_tokens)
            if overlap > 0:
                scored.append((overlap, paragraph))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scored[:top_n]]

    def _extract_section_snippets(self, page: dict, heading: str, max_items: int = 4):
        body = page.get("body_text", "")
        headings = page.get("headings", [])
        if not body or not heading:
            return []

        body_norm = self._normalize(body)
        heading_norm = self._normalize(heading)
        heading_index = headings.index(heading) if heading in headings else -1
        if heading_index == -1:
            return []

        starts = []
        pos = 0
        while True:
            pos = body_norm.find(heading_norm, pos)
            if pos == -1:
                break
            starts.append(pos)
            pos += max(1, len(heading_norm))

        if not starts:
            return []

        next_heading = headings[heading_index + 1] if heading_index + 1 < len(headings) else ""
        next_norm = self._normalize(next_heading) if next_heading else ""

        # Pick the heading occurrence that is most likely inside content.
        # Menu entries are usually far away from the next real subsection heading.
        best_start = starts[-1]
        best_score = -1
        for start in starts:
            score = 1
            if next_norm:
                next_pos = body_norm.find(next_norm, start + len(heading_norm))
                if next_pos != -1:
                    distance = next_pos - start
                    if 0 < distance <= 4000:
                        score += 1000 - distance
            if score > best_score:
                best_score = score
                best_start = start

        start_idx = best_start
        end_idx = min(len(body), start_idx + 3000)

        boundary_idx = min(heading_index + 4, len(headings) - 1)
        if boundary_idx > heading_index:
            boundary_heading = self._normalize(headings[boundary_idx])
            boundary_pos = body_norm.find(boundary_heading, start_idx + len(heading_norm))
            if boundary_pos != -1:
                end_idx = boundary_pos

        section_text = body[start_idx:end_idx].strip()
        if not section_text:
            return []

        chunks = re.split(r"(?<=[.!?])\s+", section_text)
        cleaned = [chunk.strip() for chunk in chunks if len(chunk.strip()) > 20]
        return cleaned[:max_items]

    def _extract_contact_details(self, page: dict):
        body = page.get("body_text", "")
        if not body:
            return None

        compact = re.sub(r"\s+", " ", body)
        email_matches = sorted(set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", compact)))
        phone_matches = sorted(set(re.findall(r"\+?[0-9][0-9\s\-()]{7,}[0-9]", compact)))

        address = ""
        address_match = re.search(r"Address\s+(.*?)\s+Phone\s", compact, flags=re.IGNORECASE)
        if address_match:
            address = address_match.group(1).strip(" .,-")

        if not address and not email_matches and not phone_matches:
            return None

        return {
            "address": address,
            "emails": email_matches[:3],
            "phones": phone_matches[:3],
        }

    def ask(self, question: str) -> str:
        question = question.strip()
        if not question:
            return "Please type a question."

        q_norm = self._normalize(question)

        if any(term in q_norm for term in ["all page", "all pages", "list pages", "website structure"]):
            lines = ["I found these top pages in your JSON data:"]
            for page in self.pages[:20]:
                lines.append(f"- {page.get('title', 'Untitled')}\n  {page.get('url', '')}")
            return "\n".join(lines)

        matched_pages = self._best_page_matches(question, top_n=3)

        if not matched_pages:
            return (
                "I could not find a strong match in the JSON. "
                "Try using keywords like 'contact', 'our values', 'training program', or a country name."
            )

        best_page = matched_pages[0]
        best_heading, heading_score = self._best_heading_match(question, best_page)
        section_snippets = self._extract_section_snippets(best_page, best_heading) if best_heading else []
        best_paragraphs = section_snippets or self._best_paragraphs(question, best_page)

        lines = [
            f"Best page: {best_page.get('title', 'Untitled')}",
            f"URL: {best_page.get('url', '')}",
        ]

        if any(term in q_norm for term in ["contact", "email", "phone", "address"]):
            details = self._extract_contact_details(best_page)
            if details:
                lines.append("\nContact details:")
                if details.get("address"):
                    lines.append(f"- Address: {details['address']}")
                for phone in details.get("phones", []):
                    lines.append(f"- Phone: {phone}")
                for email in details.get("emails", []):
                    lines.append(f"- Email: {email}")

        if best_heading and heading_score > 0:
            lines.append(f"Matched section: {best_heading}")

        if best_paragraphs:
            lines.append("\nRelevant info:")
            for paragraph in best_paragraphs:
                lines.append(f"- {paragraph}")
        else:
            body_text = best_page.get("body_text", "")
            preview = body_text[:700].strip()
            if preview:
                lines.append("\nI did not find close paragraphs, but here is a body preview:")
                lines.append(preview + ("..." if len(body_text) > 700 else ""))

        lines.append("\nOther possible pages:")
        for page in matched_pages[1:]:
            lines.append(f"- {page.get('title', 'Untitled')} ({page.get('url', '')})")

        return "\n".join(lines)


class WebsiteQAApp:
    def __init__(self, qa_engine: WebsiteQA):
        self.qa = qa_engine

        self.colors = {
            "bg": "#0f172a",
            "panel": "#111827",
            "panel_soft": "#1f2937",
            "card": "#f8fafc",
            "card_alt": "#eef2ff",
            "text": "#0f172a",
            "muted": "#64748b",
            "accent": "#f97316",
            "accent_dark": "#ea580c",
            "border": "#cbd5e1",
            "user_bg": "#dbeafe",
            "assistant_bg": "#fff7ed",
            "system_bg": "#ecfccb",
        }

        self.root = tk.Tk()
        self.root.title("Passerelles Numériques Explorer")
        self.root.geometry("1120x780")
        self.root.minsize(980, 700)
        self.root.configure(bg=self.colors["bg"])

        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("App.TFrame", background=self.colors["bg"])
        style.configure("Header.TFrame", background=self.colors["bg"])
        style.configure("Card.TFrame", background=self.colors["card"], relief="flat")
        style.configure("Input.TFrame", background=self.colors["panel"], relief="flat")
        style.configure(
            "Title.TLabel",
            background=self.colors["bg"],
            foreground="white",
            font=("Segoe UI", 24, "bold"),
        )
        style.configure(
            "Subtitle.TLabel",
            background=self.colors["bg"],
            foreground="#cbd5e1",
            font=("Segoe UI", 10),
        )
        style.configure(
            "Section.TLabel",
            background=self.colors["panel"],
            foreground="white",
            font=("Segoe UI", 10, "bold"),
        )
        style.configure(
            "Hint.TLabel",
            background=self.colors["panel"],
            foreground="#cbd5e1",
            font=("Segoe UI", 9),
        )
        style.configure(
            "Accent.TButton",
            font=("Segoe UI", 10, "bold"),
            padding=(16, 10),
            background=self.colors["accent"],
            foreground="white",
        )
        style.map(
            "Accent.TButton",
            background=[("active", self.colors["accent_dark"]), ("pressed", self.colors["accent_dark"])],
            foreground=[("disabled", "#f8fafc")],
        )
        style.configure(
            "Ghost.TButton",
            font=("Segoe UI", 9, "bold"),
            padding=(10, 7),
            background=self.colors["panel_soft"],
            foreground="white",
        )
        style.map(
            "Ghost.TButton",
            background=[("active", "#334155"), ("pressed", "#334155")],
        )

        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        header = ttk.Frame(self.root, style="Header.TFrame")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(22, 14))
        header.columnconfigure(0, weight=1)

        badge = tk.Label(
            header,
            text="Website JSON Assistant",
            bg=self.colors["accent"],
            fg="white",
            font=("Segoe UI", 9, "bold"),
            padx=14,
            pady=5,
        )
        badge.grid(row=0, column=0, sticky="w", pady=(0, 8))

        title = ttk.Label(header, text="Passerelles Numériques Explorer", style="Title.TLabel")
        title.grid(row=1, column=0, sticky="w")

        subtitle = ttk.Label(
            header,
            text="Ask about any scraped section and get answers from all_pages_data.json.",
            style="Subtitle.TLabel",
        )
        subtitle.grid(row=2, column=0, sticky="w", pady=(6, 0))

        body = ttk.Frame(self.root, style="App.TFrame")
        body.grid(row=1, column=0, sticky="nsew", padx=24, pady=(0, 18))
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)

        chat_card = ttk.Frame(body, style="Card.TFrame")
        chat_card.grid(row=0, column=0, sticky="nsew")
        chat_card.columnconfigure(0, weight=1)
        chat_card.rowconfigure(0, weight=1)

        self.chat_output = scrolledtext.ScrolledText(
            chat_card,
            wrap=tk.WORD,
            font=("Segoe UI", 10),
            bg=self.colors["card"],
            fg=self.colors["text"],
            insertbackground=self.colors["text"],
            relief="flat",
            borderwidth=0,
            padx=16,
            pady=14,
            spacing1=8,
            spacing2=4,
            spacing3=10,
        )
        self.chat_output.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        self.chat_output.configure(state=tk.DISABLED)
        self.chat_output.tag_configure("user", background=self.colors["user_bg"], foreground=self.colors["text"], lmargin1=8, lmargin2=8, rmargin=50)
        self.chat_output.tag_configure("assistant", background=self.colors["assistant_bg"], foreground=self.colors["text"], lmargin1=8, lmargin2=8, rmargin=8)
        self.chat_output.tag_configure("system", background=self.colors["system_bg"], foreground=self.colors["text"], lmargin1=8, lmargin2=8, rmargin=8)
        self.chat_output.tag_configure("meta", foreground=self.colors["muted"], font=("Segoe UI", 9, "italic"))

        input_card = ttk.Frame(body, style="Input.TFrame")
        input_card.grid(row=1, column=0, sticky="ew", pady=(14, 0))
        input_card.columnconfigure(0, weight=1)

        input_row = ttk.Frame(input_card, style="Input.TFrame")
        input_row.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 10))
        input_row.columnconfigure(0, weight=1)

        self.question_entry = ttk.Entry(input_row, font=("Segoe UI", 11))
        self.question_entry.grid(row=0, column=0, sticky="ew", padx=(0, 10), ipady=7)
        self.question_entry.bind("<Return>", self._on_ask)

        ask_button = ttk.Button(input_row, text="Ask", command=self._on_ask, style="Accent.TButton")
        ask_button.grid(row=0, column=1, sticky="e")

        quick_row = ttk.Frame(input_card, style="Input.TFrame")
        quick_row.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 16))

        ttk.Label(quick_row, text="Quick prompts:", style="Section.TLabel").pack(anchor="w", pady=(0, 6))

        quick_buttons = ttk.Frame(quick_row, style="Input.TFrame")
        quick_buttons.pack(fill=tk.X)

        prompts = [
            "What is the contact info in Cambodia?",
            "Show Our Values in the mission page.",
            "What does the Vietnam page say about training?",
        ]
        for prompt in prompts:
            button = ttk.Button(
                quick_buttons,
                text=prompt,
                style="Ghost.TButton",
                command=lambda value=prompt: self._set_question(value),
            )
            button.pack(side=tk.LEFT, padx=(0, 8), pady=(0, 4))

        self._append_message(
            "System",
            "Ask any question about your scraped website JSON. Use the quick prompts or type your own question.",
        )

    def _append_message(self, role: str, content: str):
        self.chat_output.configure(state=tk.NORMAL)
        tag = "assistant"
        if role.lower() == "you":
            tag = "user"
        elif role.lower() == "system":
            tag = "system"

        self.chat_output.insert(tk.END, f"{role}\n", (tag, "meta"))
        self.chat_output.insert(tk.END, f"{content}\n\n", tag)
        self.chat_output.configure(state=tk.DISABLED)
        self.chat_output.see(tk.END)

    def _set_question(self, question: str):
        self.question_entry.delete(0, tk.END)
        self.question_entry.insert(0, question)
        self.question_entry.focus_set()

    def _on_ask(self, _event=None):
        question = self.question_entry.get().strip()
        if not question:
            return

        self.question_entry.delete(0, tk.END)
        self._append_message("You", question)

        try:
            answer = self.qa.ask(question)
        except Exception as error:
            answer = f"Error while answering: {error}"

        self._append_message("Assistant", answer)

    def run(self):
        self.root.mainloop()


def main():
    parser = argparse.ArgumentParser(description="Ask questions from all_pages_data.json")
    parser.add_argument("--ask", type=str, help="Ask one question from terminal and exit")
    args = parser.parse_args()

    try:
        qa = WebsiteQA(DATA_FILE)
    except Exception as error:
        message = f"Failed to load data: {error}"
        if args.ask:
            print(message)
        else:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror("Error", message)
        return

    if args.ask:
        print(qa.ask(args.ask))
        return

    app = WebsiteQAApp(qa)
    app.run()


if __name__ == "__main__":
    main()
