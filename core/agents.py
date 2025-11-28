from typing import Dict, List, Any
import json
from .llm_client import LLMClient
from .graph_manager import SkillGraph

class Cartographer:
    """
    Agent 1: The Cartographer
    Responsible for decomposing a role into a graph of skills.
    """
    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    def map_role(self, role: str, company: str = "") -> Dict[str, Any]:
        """
        Generates a skill graph for a given role, optionally tailored to a specific company.
        Returns a dictionary compatible with SkillGraph.build_from_json.
        """
        company_context = f" focusing on the specific tech stack and interview style of '{company}'" if company else ""
        
        prompt = f"""
        Act as an expert curriculum designer and graph theorist.
        I need to learn the role: "{role}"{company_context}.
        
        Create a detailed dependency graph of skills required for this role.
        Decompose the role into granular skills (nodes) and their prerequisites (edges).
        
        Output a JSON object with two keys: "nodes" and "edges".
        
        "nodes": A list of objects, each with:
          - "id": Unique string name of the skill (e.g., "Python Basics").
          - "desc": Brief description of why this skill is needed.
          - "key_concepts": A list of 3-4 specific sub-topics/concepts to master.
          - "interview_focus": A one-sentence tip on how this is tested in interviews.
          - "resources": A list of 2-3 high-quality learning resource URLs (documentation, tutorials).
          
        "edges": A list of objects, each with:
          - "source": The prerequisite skill ID.
          - "target": The dependent skill ID.
          - "reason": Brief explanation of the dependency (e.g., "Need to know variables before loops").
          
        Ensure the graph is a Directed Acyclic Graph (DAG). 
        Include at least 10-15 nodes to make it comprehensive but manageable.
        Start from foundational concepts up to advanced topics.
        """
        
        graph_data = self.llm.generate_json(prompt)
        
        # Topological Sort and Numbering
        try:
            import networkx as nx
            G = nx.DiGraph()
            for node in graph_data.get('nodes', []):
                G.add_node(node['id'])
            for edge in graph_data.get('edges', []):
                G.add_edge(edge['source'], edge['target'])
            
            # Topological sort gives a linear ordering of vertices
            if nx.is_directed_acyclic_graph(G):
                sorted_nodes = list(nx.topological_sort(G))
                
                # Create a mapping from ID to number
                order_map = {node_id: i+1 for i, node_id in enumerate(sorted_nodes)}
                
                # Update node labels with numbers
                for node in graph_data.get('nodes', []):
                    if node['id'] in order_map:
                        num = order_map[node['id']]
                        # Prepend number to ID? No, ID must be stable. 
                        # We need a 'label' field for visualization if it doesn't exist, or update 'id' if 'label' isn't used separately.
                        # Usually agraph uses 'label' if present, else 'id'.
                        # Let's update 'label' property.
                        node['label'] = f"{num}. {node['id']}"
                        # Also update 'id' to include number? 
                        # If we update 'id', we must update 'edges' too.
                        # Updating 'id' is safer for consistent display everywhere (details panel etc).
                        
                # Let's update IDs to include numbers to ensure it shows everywhere
                # But we must update edges first
                new_id_map = {old_id: f"{order_map[old_id]}. {old_id}" for old_id in order_map}
                
                new_nodes = []
                for node in graph_data.get('nodes', []):
                    if node['id'] in new_id_map:
                        node['id'] = new_id_map[node['id']]
                        node['label'] = node['id'] # Ensure label matches
                        new_nodes.append(node)
                
                new_edges = []
                for edge in graph_data.get('edges', []):
                    if edge['source'] in new_id_map and edge['target'] in new_id_map:
                        edge['source'] = new_id_map[edge['source']]
                        edge['target'] = new_id_map[edge['target']]
                        new_edges.append(edge)
                        
                graph_data['nodes'] = new_nodes
                graph_data['edges'] = new_edges
                
        except Exception as e:
            print(f"Sorting failed: {e}")
            
        return graph_data

    def explain_concept(self, concept: str, level: str) -> str:
        """
        Explains a concept at a specific complexity level.
        Levels: "ELI5", "Beginner", "Intermediate", "Advanced", "PhD"
        """
        prompt = f"""
        Explain the concept "{concept}" to me.
        Target Audience Level: {level}.
        
        Keep it concise (max 3-4 sentences).
        """
        return self.llm.generate_text(prompt)

    def generate_analogy(self, concept: str) -> str:
        """
        Generates a real-world analogy for a concept.
        """
        prompt = f"""
        Give me a creative, real-world analogy for the technical concept: "{concept}".
        Start with "It's like..."
        Keep it fun and memorable.
        """
        return self.llm.generate_text(prompt)

    def generate_learning_strategy(self, role: str) -> str:
        """
        Generates a high-level executive summary/strategy for learning the role.
        """
        prompt = f"""
        Act as a career coach.
        Write a concise but inspiring "Learning Strategy" for someone aiming to become a "{role}".
        
        Cover:
        1. The current market demand for this role.
        2. Key focus areas (e.g., "Master the fundamentals first...").
        3. A motivational closing statement.
        
        Keep it under 200 words.
        """
        return self.llm.generate_text(prompt)

class Interviewer:
    """
    Agent 3: The Mock Interviewer
    Conducts a chat-based technical interview.
    """
    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    def get_response(self, concept: str, history: List[Dict[str, str]], user_input: str) -> str:
        """
        Generates the next interviewer response based on chat history.
        """
        # Format history for context
        conversation = ""
        for msg in history:
            conversation += f"{msg['role']}: {msg['content']}\n"
            
        prompt = f"""
        Act as a senior technical interviewer conducting a voice interview about "{concept}".
        
        Conversation History:
        {conversation}
        Candidate: {user_input}
        
        Your goal is to verify they truly understand "{concept}". 
        - If they are right, ask a follow-up or deeper question.
        - If they are wrong, gently correct them and ask a simpler question.
        - Keep responses conversational and short (under 50 words).
        
        Interviewer:
        """
        return self.llm.generate_text(prompt)

    def end_interview(self, concept: str, history: List[Dict[str, str]]) -> str:
        """
        Generates a final feedback summary for the interview.
        """
        conversation = ""
        for msg in history:
            conversation += f"{msg['role']}: {msg['content']}\n"
            
        prompt = f"""
        Act as a senior technical interviewer.
        The interview about "{concept}" has ended.
        
        Review the following conversation history:
        {conversation}
        
        Provide a concise performance summary for the candidate.
        - Highlight 1-2 strengths.
        - Highlight 1-2 areas for improvement.
        - Give a final "Hire" or "No Hire" recommendation based purely on technical depth shown.
        """
        return self.llm.generate_text(prompt)

class Assessor:
    """
    Agent 2: The Assessor
    Responsible for generating quizzes and evaluating understanding.
    """
    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    def generate_quiz(self, skill_name: str, context_desc: str) -> List[Dict[str, Any]]:
        """
        Generates a mini-quiz for a specific skill.
        """
        prompt = f"""
        Act as a strict technical interviewer.
        Create a mini-quiz to test a student's understanding of the skill: "{skill_name}".
        Context: {context_desc}
        
        Generate 5 to 10 multiple-choice questions.
        
        Output a JSON list of objects, each with:
          - "question": The question text.
          - "options": A list of 4 possible answers.
          - "correct_answer": The exact string of the correct option.
          - "explanation": Why the answer is correct.
        """
        
        response = self.llm.generate_json(prompt)
        if isinstance(response, list):
            return response
        # Handle case where LLM wraps list in a dict key like "questions"
        if isinstance(response, dict):
            for key in response:
                if isinstance(response[key], list):
                    return response[key]
        return []

    def evaluate_quiz(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Evaluates the quiz results.
        Input: List of {question, user_answer, correct_answer}
        Output: Analysis of gaps.
        """
        # Simple pass/fail logic for now, could be enhanced with LLM analysis
        score = 0
        total = len(results)
        failed_concepts = []
        
        for item in results:
            if item['user_answer'] == item['correct_answer']:
                score += 1
            else:
                failed_concepts.append(item.get('question', 'Unknown Question'))
                
        passed = (score / total) >= 0.7 if total > 0 else False
        
        return {
            "score": score,
            "total": total,
            "passed": passed,
            "failed_concepts": failed_concepts,
            "feedback": "Great job!" if passed else "You need to review these concepts."
        }

from ddgs import DDGS
import requests

class Librarian:
    def __init__(self, llm_client):
        # Initializing Librarian
        self.llm_client = llm_client

    def _validate_url(self, url: str) -> bool:
        """Checks if a URL is valid and reachable (not 404)."""
        try:
            response = requests.head(url, timeout=5, allow_redirects=True)
            return response.status_code < 400
        except:
            return False

    def get_resources(self, skill_name: str, language: str = "English", existing_count: int = 0, role_context: str = "") -> List[Dict[str, str]]:
        """
        Curates a list of learning resources for a given skill.
        Uses real YouTube search via DuckDuckGo for video accuracy.
        Supports language preference, validation, and role context.
        """
        context_str = f" for a student learning to become a '{role_context}'" if role_context else ""
        
        prompt = f"""
        Act as an expert educational librarian.
        Find or recommend 3 high-quality video tutorials (e.g., YouTube) and 2 in-depth articles/documentation for the concept: '{skill_name}'{context_str}.
        
        Target Language: {language}
        
        Return ONLY a JSON array of objects. Each object must have:
        - "title": string (Descriptive title)
        - "type": "Video" or "Article"
        - "url": string. 
            - For Articles: Provide a real, likely URL.
            - For Videos: Provide a specific SEARCH QUERY starting with "SEARCH:" (e.g., "SEARCH: {skill_name} tutorial in {language}").
            - IMPORTANT: For non-English languages, MUST include specific educational keywords in that language (e.g., "Tutorial", "Course", "Lesson", "Class") to ensure the result is educational and NOT entertainment/movie/vlog.
        - "timestamp": null
        - "description": short string
        
        JSON:
        """
        resources = self.llm_client.generate_json(prompt)
        
        valid_resources = []
        
        if isinstance(resources, list):
            for res in resources:
                # Handle Videos
                if res.get('type') == 'Video' and res.get('url', '').startswith('SEARCH:'):
                    try:
                        # FORCE DETERMINISTIC QUERY
                        # Ignore LLM's creative query. Construct a strict educational query.
                        # Format: "{Skill} {Role} tutorial {Language}"
                        # Example: "Knife Skills Chef tutorial Tamil"
                        query = f"{skill_name} {role_context} tutorial {language}"
                        
                        # Use DuckDuckGo Video Search
                        results = DDGS().videos(query, max_results=1)
                        
                        if results:
                            video = results[0]
                            res['url'] = video['content'] # DDGS returns URL in 'content'
                            # Optional: Update title to match actual video
                            # res['title'] = video['title']
                            valid_resources.append(res)
                        else:
                            # Fallback to search page
                            res['url'] = f"https://www.youtube.com/results?search_query={query}"
                            valid_resources.append(res)
                    except Exception as e:
                        print(f"Video search failed for {query}: {e}")
                        # Fallback to search page
                        res['url'] = f"https://www.youtube.com/results?search_query={query}"
                        valid_resources.append(res)
                
                # Handle Articles (Validation)
                elif res.get('type') == 'Article':
                    url = res.get('url', '')
                    if url and url.startswith('http'):
                        if self._validate_url(url):
                            valid_resources.append(res)
                        else:
                            print(f"Filtered out invalid URL: {url}")
                            # Optionally try to find a replacement or just skip
                    else:
                         valid_resources.append(res) # Keep if no URL to validate (though unlikely for article)

        return valid_resources

class Analyzer:
    """
    Agent 4: The Analyzer (Resume Gap Analysis)
    """
    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    def analyze_resume(self, resume_text: str, graph_nodes: List[Dict]) -> List[str]:
        """
        Compares resume text against graph nodes to find matches.
        Returns a list of node IDs that should be marked as completed.
        """
        nodes_list = [n['id'] for n in graph_nodes]
        prompt = f"""
        Act as a hiring manager.
        I have a list of required skills: {json.dumps(nodes_list)}
        
        Here is a candidate's resume text:
        "{resume_text[:4000]}"... (truncated)
        
        Identify which of the required skills are clearly present in the resume.
        Be generous but accurate. Synonyms are okay (e.g., "JS" matches "JavaScript").
        
        Return ONLY a JSON list of strings, where each string is exactly one of the skill IDs from the provided list.
        """
        response = self.llm.generate_json(prompt)
        if isinstance(response, list):
            return response
        return []

class ProjectManager:
    """
    Agent 5: The Project Manager
    Generates practice projects based on unlocked skills.
    """
    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    def generate_project(self, unlocked_skills: List[str]) -> str:
        """
        Proposes a project that uses the provided skills.
        """
        prompt = f"""
        Act as a coding mentor.
        My current skill set includes: {', '.join(unlocked_skills)}.
        
        Propose a single, concrete mini-project I can build to practice these specific skills.
        The project should be challenging but feasible.
        
        Return a short description (max 100 words) of the project, including:
        1. Project Name
        2. Core Features
        3. Which skills it exercises.
        """
        return self.llm.generate_text(prompt)
