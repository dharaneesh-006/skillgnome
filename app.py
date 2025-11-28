import streamlit as st
import networkx as nx
import random
from pypdf import PdfReader
from core.llm_client import LLMClient
from core.graph_manager import SkillGraph
from core.agents import Cartographer, Assessor, Interviewer, Librarian, Analyzer, ProjectManager
from core.exporter import PDFGenerator
from ui.components import render_graph, render_quiz, render_skill_details
from streamlit_mic_recorder import mic_recorder

# Page Config
st.set_page_config(
    page_title="SkillGenome",
    page_icon="🧬",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Load Custom CSS
with open('ui/styles.css') as f:
    st.markdown(f'<style>{f.read()}</style>', unsafe_allow_html=True)

# Session State Initialization
if 'graph' not in st.session_state:
    st.session_state.graph = SkillGraph()
if 'api_key' not in st.session_state:
    st.session_state.api_key = ""
if 'current_quiz' not in st.session_state:
    st.session_state.current_quiz = None
if 'quiz_skill' not in st.session_state:
    st.session_state.quiz_skill = None
if 'daily_spark' not in st.session_state:
    st.session_state.daily_spark = None

# Initialize Agents if API Key is present
cartographer = None
assessor = None
interviewer = None
librarian = None
project_manager = None

if st.session_state.api_key:
    try:
        llm_client = LLMClient(st.session_state.api_key)
        # Show connected model in sidebar (will be rendered later)
        # st.sidebar.success(f"Connected: `{llm_client.model.model_name}`") 
        
        cartographer = Cartographer(llm_client)
        assessor = Assessor(llm_client)
        interviewer = Interviewer(llm_client)
        librarian = Librarian(llm_client)
        project_manager = ProjectManager(llm_client)
    except Exception as e:
        st.error(f"Failed to initialize AI: {e}")

# Sidebar
with st.sidebar:
    st.title("🧬 SkillGenome")
    st.markdown("### The AI Competency Graph")
    
    api_key_input = st.text_input("Enter Gemini API Key", type="password")
    if api_key_input and api_key_input != st.session_state.api_key:
        st.session_state.api_key = api_key_input
        st.rerun() # Rerun to initialize agents with new key
    
    if st.session_state.api_key and hasattr(llm_client, 'model'):
         st.success(f"Connected: `{llm_client.model.model_name}`")
    
    st.markdown("---")
    
    target_role = st.text_input("Target Role", placeholder="e.g. Full Stack Developer")
    target_company = st.text_input("Target Company (Optional)", placeholder="e.g. Google, Netflix")
    
    # Adaptive Complexity Toggle
    complexity_level = st.select_slider(
        "Explanation Complexity",
        options=["ELI5", "Beginner", "Intermediate", "Advanced", "PhD"],
        value="Intermediate"
    )
    
    generate_btn = st.button("Generate Graph")
    
    st.markdown("---")
    
    # Resume Analysis
    st.markdown("### 📄 Resume Gap Analysis")
    uploaded_resume = st.file_uploader("Upload PDF Resume", type="pdf")
    if uploaded_resume and st.session_state.graph.nodes:
        if st.button("Analyze & Auto-Complete"):
            if not st.session_state.api_key:
                st.error("API Key required.")
            else:
                with st.spinner("Analyzing resume against graph..."):
                    try:
                        reader = PdfReader(uploaded_resume)
                        text = ""
                        for page in reader.pages:
                            text += page.extract_text()
                        
                        analyzer = Analyzer(LLMClient(st.session_state.api_key))
                        matched_skills = analyzer.analyze_resume(text, st.session_state.graph.to_dict()['nodes'])
                        
                        if matched_skills:
                            count = 0
                            for skill_id in matched_skills:
                                st.session_state.graph.mark_completed(skill_id)
                                count += 1
                            st.success(f"Matched and completed {count} skills!")
                            st.rerun()
                        else:
                            st.warning("No direct skill matches found.")
                    except Exception as e:
                        st.error(f"Analysis failed: {e}")

    st.markdown("---")
    
    # PDF Export
    if st.session_state.graph.nodes:
        st.markdown("### 📄 Export")
        if st.button("Generate PDF Report"):
            with st.spinner("Generating comprehensive report..."):
                # Generate strategy on the fly
                strategy = cartographer.generate_learning_strategy(target_role)
                
                pdf = PDFGenerator()
                pdf.create_report(target_role, st.session_state.graph.to_dict(), strategy)
                pdf_bytes = pdf.get_pdf_bytes()
                
                st.download_button(
                    label="Download Learning Path",
                    data=pdf_bytes,
                    file_name=f"{target_role.replace(' ', '_')}_path.pdf",
                    mime='application/pdf'
                )
            
    st.markdown("---")
    st.markdown("🟢 Completed")
    st.markdown("🔵 Current Focus")
    st.markdown("🔴 Blocked")
    st.markdown("⚫ Pending")

# Main Logic
if not st.session_state.api_key:
    st.warning("Please enter your Gemini API Key in the sidebar to start.")
    st.stop()


# Daily Spark Logic
if st.session_state.graph.nodes and not st.session_state.daily_spark:
    # Find completed nodes
    completed = [n for n in st.session_state.graph.to_dict()['nodes'] if n.get('status') == 'completed']
    if completed:
        skill = random.choice(completed)['id']
        st.session_state.daily_spark = {
            "skill": skill,
            "fact": cartographer.explain_concept(skill, "ELI5") # Re-using explain for now as a quick refresher
        }

if st.session_state.daily_spark:
    st.info(f"**⚡ Daily Spark:** Refresher on **{st.session_state.daily_spark['skill']}**: {st.session_state.daily_spark['fact']}")

# Generate Graph Flow
if generate_btn and target_role:
    with st.spinner(f"Cartographer is mapping the known universe of '{target_role}'..."):
        try:
            graph_data = cartographer.map_role(target_role, target_company)
            
            if "error" in graph_data:
                st.error(f"AI Error: {graph_data['error']}")
                if "raw" in graph_data:
                    with st.expander("View Raw Output"):
                        st.code(graph_data['raw'])
            else:
                st.session_state.graph.build_from_json(graph_data)
                st.success("Graph generated successfully!")
                st.rerun() # Force rerun to update the graph view immediately
        except Exception as e:
            st.error(f"Failed to generate graph: {e}")

# Main Content Area
# Removed columns for vertical layout

st.markdown(f"## Learning Path: {target_role if target_role else 'Not Set'}")

# Graph Visualization
graph_dict = st.session_state.graph.to_dict()
if graph_dict['nodes']:
    # The agraph component returns the ID of the clicked node
    selected_node_id = render_graph(graph_dict)
    
    if selected_node_id:
        st.session_state.selected_node = selected_node_id
    
    # Suggest Starting Point
    # Since we renumbered nodes, the one starting with "1." is the root/start.
    start_node = next((n for n in graph_dict['nodes'] if n['id'].startswith("1.")), None)
    if start_node:
        st.success(f"🚀 **Start Learning Here:** Select **{start_node['id']}** to begin your journey!")
else:
    st.info("Enter a role and click 'Generate Graph' to begin.")

st.divider() # Visual separator

# Details Panel (Horizontal below graph)
if 'selected_node' in st.session_state and st.session_state.selected_node:
    # Find node data
    node_data = next((n for n in graph_dict['nodes'] if n['id'] == st.session_state.selected_node), None)
    
    if node_data:
            render_skill_details(node_data)
            
            # --- Feature Expansion UI ---
            st.markdown("### 🧠 AI Tools")
            
            col_a, col_b, col_c = st.columns(3)
            
            with col_a:
                if st.button("Explain Concept"):
                    with st.spinner(f"Explaining as {complexity_level}..."):
                        explanation = cartographer.explain_concept(node_data['id'], complexity_level)
                        st.info(f"**{complexity_level} Explanation:**\n\n{explanation}")

            with col_b:
                if st.button("Give Analogy"):
                    with st.spinner("Thinking of an analogy..."):
                        analogy = cartographer.generate_analogy(node_data['id'])
                        st.success(f"**Analogy:**\n\n{analogy}")
            
            with col_c:
                # Language Selection
                resource_lang = st.selectbox(
                    "Video Language",
                    ["English", "Tamil", "Hindi", "Telugu", "Malayalam", "Kannada", "Spanish", "French"],
                    key=f"lang_{node_data['id']}",
                    label_visibility="collapsed"
                )

                # Initialize resource state for this node if not exists
                res_key = f"resources_{node_data['id']}"
                if res_key not in st.session_state:
                    st.session_state[res_key] = []

                if st.button("Find Resources"):
                    with st.spinner(f"Librarian is searching stacks in {resource_lang}..."):
                        # Get role from session state, default to empty string if not set
                        current_role = st.session_state.get('role', '')
                        
                        new_resources = librarian.get_resources(
                            node_data['id'], 
                            language=resource_lang, 
                            existing_count=len(st.session_state[res_key]),
                            role_context=current_role
                        )
                        if isinstance(new_resources, list):
                            # Append new resources to existing list
                            # Avoid duplicates based on URL
                            existing_urls = {r.get('url') for r in st.session_state[res_key]}
                            for nr in new_resources:
                                if nr.get('url') not in existing_urls:
                                    st.session_state[res_key].append(nr)
                        else:
                            st.warning("Could not fetch resources.")

                # Display Resources
                if st.session_state[res_key]:
                    st.markdown("**Recommended Resources:**")
                    for res in st.session_state[res_key]:
                        icon = "📺" if res.get('type') == 'Video' else "📄"
                        timestamp = f" (🕒 {res.get('timestamp')})" if res.get('timestamp') else ""
                        url = res.get('url', '#')
                        if not url.startswith('http'):
                            url = f"https://{url}"
                        st.markdown(f"{icon} [{res.get('title')}]({url}){timestamp} - _{res.get('description')}_")
                    
                    # Load More Button (only if we have some resources)
                    if st.button("Load More", key=f"more_{node_data['id']}"):
                         with st.spinner(f"Digging deeper for {resource_lang} resources..."):
                            current_role = st.session_state.get('role', '')
                            more_resources = librarian.get_resources(
                                node_data['id'], 
                                language=resource_lang, 
                                existing_count=len(st.session_state[res_key]),
                                role_context=current_role
                            )
                            if isinstance(more_resources, list):
                                existing_urls = {r.get('url') for r in st.session_state[res_key]}
                                count_added = 0
                                for nr in more_resources:
                                    if nr.get('url') not in existing_urls:
                                        st.session_state[res_key].append(nr)
                                        count_added += 1
                                
                                if count_added == 0:
                                    st.info("No unique new resources found this time.")
                                else:
                                    st.rerun() # Rerun to show new resources


            # Mock Interviewer
            with st.expander("🎤 Mock Interview", expanded=False):
                st.caption(f"Interviewing for: {node_data['id']}")
                
                # Initialize chat history for this node if not exists
                chat_key = f"chat_{node_data['id']}"
                if chat_key not in st.session_state:
                    st.session_state[chat_key] = []
                    # Initial greeting
                    st.session_state[chat_key].append({"role": "assistant", "content": f"Hello! Ready to test your knowledge on {node_data['id']}? Let's start. What is the core purpose of this concept?"})

                # Display chat history
                for msg in st.session_state[chat_key]:
                    st.chat_message(msg["role"]).write(msg["content"])

                # Voice Input
                st.write("Voice Input:")
                audio = mic_recorder(start_prompt="🎤 Start Recording", stop_prompt="⏹️ Stop", key=f"mic_{node_data['id']}")
                
                voice_text = ""
                if audio:
                    st.info("Voice captured! (STT integration pending API key)")

                # Chat input
                if prompt := st.chat_input("Type your answer..."):
                    st.session_state[chat_key].append({"role": "user", "content": prompt})
                    st.chat_message("user").write(prompt)
                    
                    with st.spinner("Interviewer is listening..."):
                        response = interviewer.get_response(node_data['id'], st.session_state[chat_key], prompt)
                        st.session_state[chat_key].append({"role": "assistant", "content": response})
                        st.chat_message("assistant").write(response)

                if st.button("End Interview", key=f"end_{node_data['id']}"):
                    with st.spinner("Analyzing interview performance..."):
                        feedback = interviewer.end_interview(node_data['id'], st.session_state[chat_key])
                        st.success("Interview Completed!")
                        st.markdown(f"### 📋 Performance Summary\n{feedback}")

            st.markdown("---")
            # ---------------------------

            # Action Buttons
            col_act1, col_act2 = st.columns(2)
            with col_act1:
                if st.button("Take Quiz"):
                    st.session_state.quiz_skill = node_data['id']
                    # Generate quiz
                    with st.spinner("Assessor is preparing your exam..."):
                        quiz = assessor.generate_quiz(node_data['id'], node_data.get('desc', ''))
                        st.session_state.current_quiz = quiz
            
            with col_act2:
                if st.button("Generate Project Idea"):
                    with st.spinner("Project Manager is brainstorming..."):
                        # Get unlocked skills (for now just use current + prerequisites)
                        prereqs = st.session_state.graph.get_all_ancestors(node_data['id'])
                        skills = list(prereqs) + [node_data['id']]
                        project_idea = project_manager.generate_project(skills)
                        st.success(f"**Project Idea:**\n\n{project_idea}")

# Quiz Modal / Section
if st.session_state.current_quiz:
    st.markdown("---")
    st.markdown(f"## 📝 Assessment: {st.session_state.quiz_skill}")
    
    answers = render_quiz(st.session_state.current_quiz, st.session_state.quiz_skill)
    
    if answers:
        # Evaluate
        results = []
        for i, q in enumerate(st.session_state.current_quiz):
            results.append({
                "question": q['question'],
                "user_answer": answers[i],
                "correct_answer": q['correct_answer']
            })
            
        evaluation = assessor.evaluate_quiz(results)
        
        if evaluation['passed']:
            st.balloons()
            st.success(f"Passed! Score: {evaluation['score']}/{evaluation['total']}")
            st.session_state.graph.mark_completed(st.session_state.quiz_skill)
            st.session_state.current_quiz = None # Close quiz
            st.rerun()
        else:
            st.error(f"Failed. Score: {evaluation['score']}/{evaluation['total']}")
            st.markdown(f"**Feedback:** {evaluation['feedback']}")
            st.markdown("**Failed Concepts:**")
            for fc in evaluation['failed_concepts']:
                st.markdown(f"- {fc}")
            
            # Logic to flag blockers could go here
            # For now, just reset quiz to allow retry
            if st.button("Close Quiz"):
                st.session_state.current_quiz = None
                st.rerun()
