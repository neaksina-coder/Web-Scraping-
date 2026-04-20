import argparse
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

from website_qa import DATA_FILE, WebsiteQA


class WebsiteQAApp:
    def __init__(self, qa_engine: WebsiteQA):
        self.qa = qa_engine
        self.output_language = tk.StringVar(value="km")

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
            answer = self.qa.ask(question, output_language=self.output_language.get())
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
