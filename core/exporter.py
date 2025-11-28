from fpdf import FPDF
import datetime

class PDFGenerator(FPDF):
    def header(self):
        self.set_font('Arial', 'B', 15)
        self.cell(0, 10, 'SkillGenome Learning Path', 0, 1, 'C')
        self.ln(5)

    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        self.cell(0, 10, f'Page {self.page_no()}', 0, 0, 'C')

    def sanitize_text(self, text: str) -> str:
        """
        Sanitizes text to be compatible with latin-1 encoding.
        Replaces common incompatible characters.
        """
        replacements = {
            '\u2018': "'", '\u2019': "'", # Smart quotes
            '\u201c': '"', '\u201d': '"', # Smart double quotes
            '\u2013': '-', '\u2014': '-', # Dashes
            '\u2022': '-', # Bullet
            '💡': 'Tip:', # Emoji replacement
            '🕒': 'Time:',
            '📺': '[Video]',
            '📄': '[Doc]',
        }
        for char, replacement in replacements.items():
            text = text.replace(char, replacement)
        
        # Fallback: encode to latin-1, replacing errors with '?'
        return text.encode('latin-1', 'replace').decode('latin-1')

    def create_report(self, role: str, graph_data: dict, strategy: str = ""):
        self.add_page()
        
        # Title
        self.set_font('Arial', 'B', 16)
        self.cell(0, 10, self.sanitize_text(f'Learning Path: {role}'), 0, 1, 'L')
        self.set_font('Arial', '', 10)
        self.cell(0, 10, f'Generated on: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}', 0, 1, 'L')
        self.ln(5)

        # Executive Summary
        if strategy:
            self.set_font('Arial', 'B', 12)
            self.cell(0, 10, 'Executive Summary', 0, 1, 'L')
            self.set_font('Arial', '', 10)
            self.multi_cell(0, 5, self.sanitize_text(strategy))
            self.ln(10)

        # Skills Section
        self.set_font('Arial', 'B', 14)
        self.cell(0, 10, 'Curriculum Breakdown', 0, 1, 'L')
        self.ln(5)

        nodes = graph_data.get('nodes', [])
        
        # Group by status
        status_groups = {'completed': [], 'current': [], 'pending': [], 'blocked': []}
        for node in nodes:
            status = node.get('status', 'pending')
            if status in status_groups:
                status_groups[status].append(node)
            else:
                status_groups['pending'].append(node)

        for status, skill_list in status_groups.items():
            if not skill_list:
                continue
                
            self.set_font('Arial', 'B', 12)
            self.set_text_color(100, 100, 100)
            self.cell(0, 10, status.upper(), 0, 1, 'L')
            self.set_text_color(0, 0, 0)
            
            for skill in skill_list:
                # Skill Title
                self.set_font('Arial', 'B', 11)
                self.cell(0, 8, self.sanitize_text(f"- {skill['id']}"), 0, 1, 'L')
                
                # Description
                desc = skill.get('description', 'No description')
                self.set_font('Arial', '', 10)
                self.multi_cell(0, 5, self.sanitize_text(desc))
                
                # Key Concepts
                concepts = skill.get('key_concepts', [])
                if concepts:
                    self.ln(2)
                    self.set_font('Arial', 'B', 9)
                    self.cell(0, 5, "Key Concepts:", 0, 1, 'L')
                    self.set_font('Arial', '', 9)
                    for concept in concepts:
                        self.cell(5)
                        self.cell(0, 5, self.sanitize_text(f"- {concept}"), 0, 1, 'L')

                # Interview Focus
                focus = skill.get('interview_focus', '')
                if focus:
                    self.ln(2)
                    self.set_font('Arial', 'B', 9)
                    self.cell(0, 5, "Interview Tip:", 0, 1, 'L')
                    self.set_font('Arial', 'I', 9)
                    self.multi_cell(0, 5, self.sanitize_text(focus))
                
                # Resources (if any)
                resources = skill.get('resources', [])
                if resources:
                    self.ln(2)
                    self.set_font('Arial', 'I', 9)
                    self.cell(0, 5, "Recommended Resources:", 0, 1, 'L')
                    self.set_text_color(0, 0, 255) # Blue links
                    for res in resources:
                        # Handle both string URLs and object resources (from Librarian)
                        if isinstance(res, dict):
                            title = res.get('title', 'Link')
                            url = res.get('url', '#')
                            self.cell(0, 5, self.sanitize_text(f"  - {title}"), 0, 1, 'L', link=url)
                        else:
                            self.cell(0, 5, self.sanitize_text(f"  - {res}"), 0, 1, 'L', link=res)
                    self.set_text_color(0, 0, 0) # Reset color
                
                self.ln(4)
            
            self.ln(5)

    def get_pdf_bytes(self):
        return self.output(dest='S').encode('latin-1', 'replace')
