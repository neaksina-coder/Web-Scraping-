import json
from pathlib import Path
import re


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
		self._khmer_cache = {}

		if not isinstance(self.pages, list):
			raise ValueError("JSON data must be a list of page objects")

	@staticmethod
	def _normalize(text: str) -> str:
		return re.sub(r"\s+", " ", text.lower()).strip()

	@staticmethod
	def _tokenize(text: str) -> set:
		words = re.findall(r"[a-zA-Z0-9]+", text.lower())
		return {w for w in words if len(w) > 2 and w not in STOP_WORDS}

	@staticmethod
	def _chunk_lines_for_translation(lines, max_chars: int = 2200):
		chunks = []
		current = []
		current_len = 0

		for line in lines:
			line_len = len(line) + 1
			if current and current_len + line_len > max_chars:
				chunks.append("\n".join(current))
				current = [line]
				current_len = line_len
			else:
				current.append(line)
				current_len += line_len

		if current:
			chunks.append("\n".join(current))

		return chunks

	def _translate_to_khmer(self, text: str) -> str:
		if text in self._khmer_cache:
			return self._khmer_cache[text]

		try:
			from deep_translator import GoogleTranslator
		except Exception:
			return text

		translator = GoogleTranslator(source="auto", target="km")
		chunks = self._chunk_lines_for_translation(text.splitlines())
		translated_chunks = []

		for chunk in chunks:
			try:
				translated_chunks.append(translator.translate(chunk))
			except Exception:
				translated_chunks.append(chunk)

		translated_text = "\n".join(translated_chunks)
		self._khmer_cache[text] = translated_text
		return translated_text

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

	def _confidence_score(self, question: str, page: dict, heading_score: int, paragraphs: list) -> int:
		query_tokens = self._tokenize(question)
		if not query_tokens:
			return 0

		title = page.get("title", "")
		url = page.get("url", "")
		headings = page.get("headings", [])
		page_tokens = self._tokenize(" ".join([title, url, " ".join(headings)]))
		page_overlap = len(query_tokens & page_tokens)

		paragraph_overlap = 0
		for paragraph in paragraphs:
			p_tokens = self._tokenize(paragraph)
			paragraph_overlap = max(paragraph_overlap, len(query_tokens & p_tokens))

		score = (page_overlap * 2) + max(0, heading_score) + paragraph_overlap
		return min(100, max(0, score * 5))

	@staticmethod
	def _confidence_label(score: int) -> str:
		if score >= 70:
			return "High"
		if score >= 40:
			return "Medium"
		return "Low"

	def ask(self, question: str, output_language: str = "en") -> str:
		result = self.ask_with_metadata(question, output_language=output_language)
		if not result.get("success"):
			error = result.get("error", {})
			return error.get("message", "An unexpected error occurred.")
		return result.get("data", {}).get("answer_text", "")

	def ask_with_metadata(self, question: str, output_language: str = "en") -> dict:
		question = question.strip()
		if not question:
			return {
				"success": False,
				"error": {
					"code": "VALIDATION_FAILED",
					"message": "Please type a question.",
				},
			}

		q_norm = self._normalize(question)

		if any(term in q_norm for term in ["all page", "all pages", "list pages", "website structure"]):
			lines = ["I found these top pages in your JSON data:"]
			for page in self.pages[:20]:
				lines.append(f"- {page.get('title', 'Untitled')}\n  {page.get('url', '')}")
			answer = "\n".join(lines)
			if output_language.lower() in {"km", "kh", "khmer"}:
				translated = self._translate_to_khmer(answer)
				answer = translated if translated else answer

			return {
				"success": True,
				"data": {
					"answer_text": answer,
					"confidence": {"label": "Low", "score": 20},
					"source": None,
					"other_possible_pages": [],
				},
			}

		matched_pages = self._best_page_matches(question, top_n=3)

		if not matched_pages:
			return {
				"success": False,
				"error": {
					"code": "NO_MATCH",
					"message": (
						"I could not find a strong match in the JSON. "
						"Try using keywords like 'contact', 'our values', 'training program', or a country name."
					),
				},
			}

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

		answer = "\n".join(lines)
		score = self._confidence_score(question, best_page, heading_score, best_paragraphs)
		confidence = {
			"label": self._confidence_label(score),
			"score": score,
		}
		source = {
			"title": best_page.get("title", "Untitled"),
			"url": best_page.get("url", ""),
			"matched_section": best_heading if best_heading and heading_score > 0 else "",
		}
		other_pages = [
			{
				"title": page.get("title", "Untitled"),
				"url": page.get("url", ""),
			}
			for page in matched_pages[1:]
		]

		if output_language.lower() in {"km", "kh", "khmer"}:
			translated = self._translate_to_khmer(answer)
			answer = translated if translated else answer

		return {
			"success": True,
			"data": {
				"answer_text": answer,
				"confidence": confidence,
				"source": source,
				"other_possible_pages": other_pages,
			},
		}