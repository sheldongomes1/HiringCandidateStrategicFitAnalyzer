import json
import os
import logging
from openai import OpenAI

# The newest OpenAI model is "gpt-4o" which was released May 13, 2024.
# Do not change this unless explicitly requested by the user
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
openai_client = OpenAI(api_key=OPENAI_API_KEY)

def extract_job_dimensions(job_description):
    """
    First AI call - Extract weighted dimensions from job description
    """
    prompt = f"""
    Analyze the following job description and extract 5 key dimensions that are most important for this role.
    Base your analysis ONLY on what is explicitly mentioned in the job description.
    For each dimension, provide a weight (1-10 scale) indicating its importance.
    The weights should sum to approximately 50 points total.
    
    CRITICAL: Only extract dimensions that are clearly stated or directly implied by the job requirements. 
    Do not make assumptions about company culture, industry standards, or role expectations beyond what is written.
    
    Respond with JSON in this exact format:
    {{
        "dimensions": [
            {{"name": "Technical Skills", "weight": 12}},
            {{"name": "Communication", "weight": 8}},
            {{"name": "Leadership", "weight": 10}},
            {{"name": "Problem Solving", "weight": 11}},
            {{"name": "Industry Experience", "weight": 9}}
        ]
    }}
    
    Job Description:
    {job_description}
    """
    
    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are an expert HR analyst specializing in job requirement analysis."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        return result['dimensions']
        
    except Exception as e:
        logging.error(f"Error extracting job dimensions: {str(e)}")
        raise Exception(f"Failed to analyze job description: {str(e)}")

def score_resume_against_dimensions(resume_text, dimensions, job_description, candidate_name="", position_title=""):
    """
    Second AI call - Score resume against the extracted dimensions
    """
    dimensions_text = "\n".join([f"- {d['name']} (weight: {d['weight']})" for d in dimensions])
    
    # Set up personalized references
    candidate_ref = candidate_name if candidate_name else "the candidate"
    position_ref = f"the {position_title}" if position_title else "this role"
    
    prompt = f"""
    Analyze the following resume against these specific job dimensions and provide a comprehensive assessment for {candidate_ref}.
    
    Job Description:
    {job_description}
    
    Job Dimensions:
    {dimensions_text}
    
    For each dimension, provide a score from 0-10 based on how well {candidate_ref} matches.
    Also provide:
    - A 1-word career label that best describes {candidate_ref}
    - An overall AI fit score (0-100) for {candidate_ref}
    - A weather forecast icon (☀️ for excellent fit, ⛅ for good fit, ☁️ for average fit, 🌧️ for poor fit)
    - Value timeline predictions for years 1, 3, 5, and 10 based on {candidate_ref}'s progression from the SPECIFIC role described in the job posting
    - Detailed insights about {candidate_ref}'s strengths and areas for improvement, referencing {candidate_ref} by name throughout
    
    IMPORTANT: 
    1. Base the value timeline on realistic career progression starting from the exact role in the job description as Year 0 baseline.
    2. Consider the role level, industry, and typical advancement paths when projecting future value.
    3. The role in the job description is the starting point - project realistic career growth from there.
    4. CRITICAL: Only reference information that is explicitly stated in the resume. Do not make assumptions about companies, roles, or experiences not mentioned in the resume.
    5. Focus your insights on actual skills, experiences, and achievements documented in the resume versus job requirements.
    
    Respond with JSON in this exact format:
    {{
        "scores": [8, 6, 7, 9, 5],
        "career_label": "Strategist",
        "fit_score": 75,
        "weather_icon": "⛅",
        "value_timeline": {{
            "year_1": "Strong contributor with immediate impact in [specific role from JD]",
            "year_3": "Advanced [role level] with expanded responsibilities",
            "year_5": "Senior [career track] with strategic influence",
            "year_10": "Leadership/expert position based on this career trajectory"
        }},
        "insights": "Detailed analysis of candidate strengths, weaknesses, and potential..."
    }}
    
    Resume:
    {resume_text}
    """
    
    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are an expert talent assessment specialist with deep experience in candidate evaluation."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        return result
        
    except Exception as e:
        logging.error(f"Error scoring resume: {str(e)}")
        raise Exception(f"Failed to analyze resume: {str(e)}")

def generate_ai_coaching_recommendations(job_description, resume_text, dimensions, scores, career_label):
    """
    Generate personalized AI coaching recommendations based on skill gaps and career goals
    """
    # Create skill gap analysis
    skill_gaps = []
    strengths = []
    
    for i, dimension in enumerate(dimensions):
        score = scores[i]
        if score < 7:
            skill_gaps.append({"name": dimension['name'], "score": score, "weight": dimension['weight']})
        elif score >= 8:
            strengths.append({"name": dimension['name'], "score": score, "weight": dimension['weight']})
    
    prompt = f"""
    Based on the candidate analysis, create personalized AI coaching recommendations for career advancement.
    
    Current Status:
    - Career Label: {career_label}
    - Key Strengths: {[s['name'] for s in strengths]}
    - Areas for Development: {[g['name'] for g in skill_gaps]}
    
    Job Requirements Analysis:
    {job_description[:1000]}...
    
    Provide specific, actionable coaching recommendations in JSON format:
    {{
        "immediate_actions": [
            {{"action": "Specific actionable step", "timeline": "1-3 months", "priority": "high"}},
            {{"action": "Another immediate action", "timeline": "2-4 weeks", "priority": "medium"}}
        ],
        "skill_development": [
            {{"skill": "Skill name", "resources": ["Online course", "Certification program"], "timeline": "3-6 months"}},
            {{"skill": "Another skill", "resources": ["Book recommendation", "Practice project"], "timeline": "2-4 months"}}
        ],
        "career_positioning": [
            {{"strategy": "Positioning strategy", "benefit": "Expected outcome"}},
            {{"strategy": "Another strategy", "benefit": "Another benefit"}}
        ],
        "networking_focus": [
            {{"area": "Specific networking area", "approach": "How to approach it"}},
            {{"area": "Another area", "approach": "Another approach"}}
        ]
    }}
    
    Focus on practical, specific advice that bridges current skills to job requirements.
    """
    
    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are an expert career coach and talent development specialist with deep knowledge of skill progression pathways."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        return result
        
    except Exception as e:
        logging.error(f"Error generating coaching recommendations: {str(e)}")
        # Return fallback structure
        return {
            "immediate_actions": [
                {"action": "Schedule informational interviews with industry professionals", "timeline": "2-4 weeks", "priority": "high"},
                {"action": "Update LinkedIn profile with recent achievements", "timeline": "1 week", "priority": "medium"}
            ],
            "skill_development": [
                {"skill": "Leadership Communication", "resources": ["Coursera Leadership Course", "Toastmasters International"], "timeline": "3-6 months"}
            ],
            "career_positioning": [
                {"strategy": "Highlight cross-functional project experience", "benefit": "Demonstrates versatility and collaboration skills"}
            ],
            "networking_focus": [
                {"area": "Industry conferences and meetups", "approach": "Attend monthly events and engage in meaningful conversations"}
            ]
        }

def analyze_candidate_fit(job_description, resume_text, linkedin_data=None, candidate_name="", position_title=""):
    """
    Main function that orchestrates the complete AI analysis including coaching recommendations
    """
    try:
        # Step 1: Extract dimensions from job description
        logging.info("Extracting job dimensions...")
        dimensions = extract_job_dimensions(job_description)
        
        # Step 2: Score resume against dimensions
        logging.info("Scoring resume against dimensions...")
        scoring_result = score_resume_against_dimensions(resume_text, dimensions, job_description, candidate_name, position_title)
        
        # Step 3: Generate AI coaching recommendations
        logging.info("Generating AI coaching recommendations...")
        coaching_recommendations = generate_ai_coaching_recommendations(
            job_description, resume_text, dimensions, 
            scoring_result['scores'], scoring_result['career_label']
        )
        
        # Combine results
        final_result = {
            'dimensions': dimensions,
            'scores': scoring_result['scores'],
            'career_label': scoring_result['career_label'],
            'fit_score': scoring_result['fit_score'],
            'weather_icon': scoring_result['weather_icon'],
            'value_timeline': scoring_result['value_timeline'],
            'insights': scoring_result['insights'],
            'coaching_recommendations': coaching_recommendations
        }
        
        logging.info("AI analysis completed successfully")
        return final_result
        
    except Exception as e:
        logging.error(f"Error in candidate fit analysis: {str(e)}")
        raise Exception(f"AI analysis failed: {str(e)}")
