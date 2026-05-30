import requests
from bs4 import BeautifulSoup
import re
from fake_useragent import UserAgent
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service
import os
import time
import json
import logging

def setup_driver():
    """Setup Chrome driver with appropriate options for Replit environment"""
    chrome_options = Options()
    chrome_options.add_argument("--headless")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--window-size=1920,1080")
    chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")

    # In containerized prod (Cloud Run), use the system Chromium/chromedriver
    # provided via env vars; locally/on Replit, fall back to webdriver_manager.
    chrome_bin = os.environ.get("CHROME_BIN")
    if chrome_bin:
        chrome_options.binary_location = chrome_bin

    try:
        driver_path = os.environ.get("CHROMEDRIVER_PATH")
        service = Service(driver_path) if driver_path else Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        return driver
    except Exception as e:
        logging.error(f"Error setting up Chrome driver: {e}")
        return None

def extract_comprehensive_linkedin_profile(linkedin_url):
    """
    Extract comprehensive information from a LinkedIn profile including:
    - Basic info (name, headline, location)
    - About section
    - Full work experience
    - Education
    - Skills & endorsements
    - Recommendations
    - Licenses & certifications
    - Recent posts/activity
    """
    driver = None
    try:
        driver = setup_driver()
        if not driver:
            return create_error_response(linkedin_url, "Failed to initialize browser driver")
        
        # Navigate to the profile
        driver.get(linkedin_url)
        time.sleep(3)
        
        # Check if profile is accessible (not private/requires login)
        if check_profile_accessibility(driver):
            return create_insufficient_data_response(linkedin_url)
        
        profile_data = {
            'profile_url': linkedin_url,
            'data_source': 'linkedin_comprehensive',
            'extraction_timestamp': time.strftime('%Y-%m-%d %H:%M:%S')
        }
        
        # Extract basic information
        profile_data.update(extract_basic_info(driver))
        
        # Extract about section
        profile_data['about'] = extract_about_section(driver)
        
        # Extract work experience
        profile_data['experience'] = extract_work_experience(driver)
        
        # Extract education
        profile_data['education'] = extract_education(driver)
        
        # Extract skills
        profile_data['skills'] = extract_skills(driver)
        
        # Extract licenses and certifications
        profile_data['certifications'] = extract_certifications(driver)
        
        # Try to extract recent posts/activity
        profile_data['recent_activity'] = extract_recent_activity(driver, linkedin_url)
        
        # Extract recommendations if available
        profile_data['recommendations'] = extract_recommendations(driver)
        
        # Validate data completeness
        if is_profile_data_sufficient(profile_data):
            return profile_data
        else:
            return create_insufficient_data_response(linkedin_url)
            
    except Exception as e:
        logging.error(f"Error extracting comprehensive LinkedIn profile: {e}")
        return create_error_response(linkedin_url, str(e))
    finally:
        if driver:
            driver.quit()

def check_profile_accessibility(driver):
    """Check if profile requires login or is private"""
    try:
        # Look for login prompts or private profile indicators
        login_indicators = [
            "Sign in to LinkedIn",
            "Join LinkedIn",
            "This profile is private",
            "authwall",
            "guest_homepage"
        ]
        
        page_source = driver.page_source.lower()
        for indicator in login_indicators:
            if indicator.lower() in page_source:
                return True
                
        # Check for common profile elements
        try:
            WebDriverWait(driver, 5).until(
                EC.presence_of_element_located((By.TAG_NAME, "h1"))
            )
            return False
        except TimeoutException:
            return True
            
    except Exception:
        return True

def extract_basic_info(driver):
    """Extract name, headline, and location"""
    info = {}
    try:
        # Name
        name_selectors = [
            "h1.text-heading-xlarge",
            "h1[data-generated-suggestion-target]",
            ".pv-text-details__left-panel h1"
        ]
        info['name'] = get_text_by_selectors(driver, name_selectors)
        
        # Headline
        headline_selectors = [
            ".text-body-medium.break-words",
            ".pv-text-details__left-panel .text-body-medium",
            "[data-generated-suggestion-target='topcard-headline']"
        ]
        info['headline'] = get_text_by_selectors(driver, headline_selectors)
        
        # Location
        location_selectors = [
            ".text-body-small.inline.t-black--light.break-words",
            ".pv-text-details__left-panel .text-body-small",
            ".pb2.t-black--light.text-body-small"
        ]
        info['location'] = get_text_by_selectors(driver, location_selectors)
        
    except Exception as e:
        logging.error(f"Error extracting basic info: {e}")
        
    return info

def extract_about_section(driver):
    """Extract the about/summary section"""
    try:
        about_selectors = [
            ".pv-shared-text-with-see-more .inline-show-more-text",
            ".pv-about-section .pv-about__summary-text",
            "[data-generated-suggestion-target='about-section'] .inline-show-more-text",
            ".core-section-container__content .inline-show-more-text"
        ]
        
        about_text = get_text_by_selectors(driver, about_selectors)
        
        # Try to click "see more" if available
        try:
            see_more_button = driver.find_element(By.CSS_SELECTOR, ".inline-show-more-text__button")
            if see_more_button and see_more_button.is_displayed():
                driver.execute_script("arguments[0].click();", see_more_button)
                time.sleep(1)
                about_text = get_text_by_selectors(driver, about_selectors)
        except:
            pass
            
        return about_text
        
    except Exception as e:
        logging.error(f"Error extracting about section: {e}")
        return ""

def extract_work_experience(driver):
    """Extract detailed work experience"""
    experiences = []
    try:
        # Try to find experience section
        exp_selectors = [
            ".pv-profile-section.experience-section",
            "[data-generated-suggestion-target='experience-section']",
            ".core-section-container[data-section='experience']"
        ]
        
        for selector in exp_selectors:
            try:
                exp_section = driver.find_element(By.CSS_SELECTOR, selector)
                exp_items = exp_section.find_elements(By.CSS_SELECTOR, ".pv-entity__summary-info, .pvs-entity")
                
                for item in exp_items[:10]:  # Limit to first 10 experiences
                    try:
                        exp_data = {}
                        
                        # Job title
                        title_elem = item.find_element(By.CSS_SELECTOR, "h3, .t-16.t-black.t-bold")
                        exp_data['title'] = title_elem.text.strip() if title_elem else ""
                        
                        # Company
                        company_elem = item.find_element(By.CSS_SELECTOR, ".pv-entity__secondary-title, .t-14.t-black--light")
                        exp_data['company'] = company_elem.text.strip() if company_elem else ""
                        
                        # Duration
                        duration_elem = item.find_element(By.CSS_SELECTOR, ".pv-entity__dates, .t-12.t-black--light")
                        exp_data['duration'] = duration_elem.text.strip() if duration_elem else ""
                        
                        # Description
                        desc_elem = item.find_element(By.CSS_SELECTOR, ".pv-entity__description, .inline-show-more-text")
                        exp_data['description'] = desc_elem.text.strip() if desc_elem else ""
                        
                        if exp_data.get('title') or exp_data.get('company'):
                            experiences.append(exp_data)
                            
                    except NoSuchElementException:
                        continue
                        
                if experiences:
                    break
                    
            except NoSuchElementException:
                continue
                
    except Exception as e:
        logging.error(f"Error extracting work experience: {e}")
        
    return experiences

def extract_education(driver):
    """Extract education information"""
    education = []
    try:
        edu_selectors = [
            ".pv-profile-section.education-section",
            "[data-generated-suggestion-target='education-section']",
            ".core-section-container[data-section='education']"
        ]
        
        for selector in edu_selectors:
            try:
                edu_section = driver.find_element(By.CSS_SELECTOR, selector)
                edu_items = edu_section.find_elements(By.CSS_SELECTOR, ".pv-entity__summary-info, .pvs-entity")
                
                for item in edu_items[:5]:  # Limit to first 5 education entries
                    try:
                        edu_data = {}
                        
                        # School name
                        school_elem = item.find_element(By.CSS_SELECTOR, "h3, .t-16.t-black.t-bold")
                        edu_data['school'] = school_elem.text.strip() if school_elem else ""
                        
                        # Degree
                        degree_elem = item.find_element(By.CSS_SELECTOR, ".pv-entity__degree-name, .t-14.t-black--light")
                        edu_data['degree'] = degree_elem.text.strip() if degree_elem else ""
                        
                        # Duration
                        duration_elem = item.find_element(By.CSS_SELECTOR, ".pv-entity__dates, .t-12.t-black--light")
                        edu_data['duration'] = duration_elem.text.strip() if duration_elem else ""
                        
                        if edu_data.get('school') or edu_data.get('degree'):
                            education.append(edu_data)
                            
                    except NoSuchElementException:
                        continue
                        
                if education:
                    break
                    
            except NoSuchElementException:
                continue
                
    except Exception as e:
        logging.error(f"Error extracting education: {e}")
        
    return education

def extract_skills(driver):
    """Extract skills and endorsements"""
    skills = []
    try:
        skills_selectors = [
            ".pv-skill-category-entity__name-text",
            ".pvs-entity__path",
            ".pv-skill-entity__skill-name"
        ]
        
        for selector in skills_selectors:
            try:
                skill_elements = driver.find_elements(By.CSS_SELECTOR, selector)
                for elem in skill_elements[:20]:  # Limit to first 20 skills
                    skill_text = elem.text.strip()
                    if skill_text and skill_text not in skills:
                        skills.append(skill_text)
                        
                if skills:
                    break
                    
            except NoSuchElementException:
                continue
                
    except Exception as e:
        logging.error(f"Error extracting skills: {e}")
        
    return skills

def extract_certifications(driver):
    """Extract licenses and certifications"""
    certifications = []
    try:
        cert_selectors = [
            ".pv-profile-section.licenses-section",
            "[data-generated-suggestion-target='licenses-section']",
            ".core-section-container[data-section='licenses']"
        ]
        
        for selector in cert_selectors:
            try:
                cert_section = driver.find_element(By.CSS_SELECTOR, selector)
                cert_items = cert_section.find_elements(By.CSS_SELECTOR, ".pv-entity__summary-info, .pvs-entity")
                
                for item in cert_items[:10]:  # Limit to first 10 certifications
                    try:
                        cert_data = {}
                        
                        # Certification name
                        name_elem = item.find_element(By.CSS_SELECTOR, "h3, .t-16.t-black.t-bold")
                        cert_data['name'] = name_elem.text.strip() if name_elem else ""
                        
                        # Issuing organization
                        org_elem = item.find_element(By.CSS_SELECTOR, ".pv-entity__secondary-title, .t-14.t-black--light")
                        cert_data['issuer'] = org_elem.text.strip() if org_elem else ""
                        
                        # Date
                        date_elem = item.find_element(By.CSS_SELECTOR, ".pv-entity__dates, .t-12.t-black--light")
                        cert_data['date'] = date_elem.text.strip() if date_elem else ""
                        
                        if cert_data.get('name'):
                            certifications.append(cert_data)
                            
                    except NoSuchElementException:
                        continue
                        
                if certifications:
                    break
                    
            except NoSuchElementException:
                continue
                
    except Exception as e:
        logging.error(f"Error extracting certifications: {e}")
        
    return certifications

def extract_recent_activity(driver, profile_url):
    """Extract recent posts and activity"""
    posts = []
    try:
        # Try to navigate to activity/posts page
        activity_url = f"{profile_url.rstrip('/')}/recent-activity/"
        driver.get(activity_url)
        time.sleep(3)
        
        # Look for posts
        post_selectors = [
            ".feed-shared-update-v2__description-wrapper",
            ".feed-shared-text",
            ".feed-shared-inline-show-more-text"
        ]
        
        for selector in post_selectors:
            try:
                post_elements = driver.find_elements(By.CSS_SELECTOR, selector)
                for elem in post_elements[:5]:  # Limit to first 5 posts
                    post_text = elem.text.strip()
                    if post_text and len(post_text) > 50:  # Only meaningful posts
                        posts.append(post_text[:500])  # Truncate very long posts
                        
                if posts:
                    break
                    
            except NoSuchElementException:
                continue
                
    except Exception as e:
        logging.error(f"Error extracting recent activity: {e}")
        
    return posts

def extract_recommendations(driver):
    """Extract recommendations"""
    recommendations = []
    try:
        rec_selectors = [
            ".pv-recommendation-entity__text",
            ".recommendation-text",
            ".pv-shared-text-with-see-more"
        ]
        
        for selector in rec_selectors:
            try:
                rec_elements = driver.find_elements(By.CSS_SELECTOR, selector)
                for elem in rec_elements[:5]:  # Limit to first 5 recommendations
                    rec_text = elem.text.strip()
                    if rec_text and len(rec_text) > 50:
                        recommendations.append(rec_text[:300])  # Truncate long recommendations
                        
                if recommendations:
                    break
                    
            except NoSuchElementException:
                continue
                
    except Exception as e:
        logging.error(f"Error extracting recommendations: {e}")
        
    return recommendations

def get_text_by_selectors(driver, selectors):
    """Try multiple selectors to get text content"""
    for selector in selectors:
        try:
            element = driver.find_element(By.CSS_SELECTOR, selector)
            if element and element.text.strip():
                return element.text.strip()
        except NoSuchElementException:
            continue
    return ""

def is_profile_data_sufficient(profile_data):
    """Check if extracted profile data is sufficient for analysis"""
    required_fields = ['name', 'headline']
    basic_info_available = any(profile_data.get(field) for field in required_fields)
    
    additional_data = any([
        profile_data.get('about'),
        profile_data.get('experience'),
        profile_data.get('education'),
        profile_data.get('skills')
    ])
    
    return basic_info_available and additional_data

def create_insufficient_data_response(linkedin_url):
    """Create response for insufficient LinkedIn data"""
    return {
        'profile_url': linkedin_url,
        'data_source': 'linkedin_insufficient',
        'error_type': 'insufficient_data',
        'message': 'Insufficient information available in the LinkedIn profile. The profile may be private or have limited public information. Please supplement with a resume for better analysis.',
        'name': '',
        'headline': '',
        'about': '',
        'experience': [],
        'education': [],
        'skills': [],
        'certifications': [],
        'recent_activity': [],
        'recommendations': []
    }

def create_error_response(linkedin_url, error_message):
    """Create response for extraction errors"""
    return {
        'profile_url': linkedin_url,
        'data_source': 'linkedin_error',
        'error_type': 'extraction_error',
        'message': f'Error accessing LinkedIn profile: {error_message}',
        'name': '',
        'headline': '',
        'about': '',
        'experience': [],
        'education': [],
        'skills': [],
        'certifications': [],
        'recent_activity': [],
        'recommendations': []
    }

def extract_linkedin_profile_info(linkedin_url):
    """
    Main function for LinkedIn profile extraction - tries comprehensive extraction first,
    falls back to basic extraction if needed
    """
    # Try comprehensive extraction first
    comprehensive_data = extract_comprehensive_linkedin_profile(linkedin_url)
    
    # If comprehensive extraction failed or returned insufficient data, try basic extraction
    if (comprehensive_data.get('data_source') in ['linkedin_error', 'linkedin_insufficient'] or 
        not is_profile_data_sufficient(comprehensive_data)):
        
        logging.info("Comprehensive extraction failed, trying basic extraction...")
        return extract_basic_linkedin_profile(linkedin_url)
    
    return comprehensive_data

def extract_basic_linkedin_profile(linkedin_url):
    """
    Enhanced basic LinkedIn profile extraction using requests/BeautifulSoup
    """
    try:
        if not linkedin_url or 'linkedin.com/in/' not in linkedin_url:
            return create_error_response(linkedin_url, "Invalid LinkedIn URL")
            
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }
        
        session = requests.Session()
        session.headers.update(headers)
        
        response = session.get(linkedin_url, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Extract name from multiple sources
        name = ""
        title_tag = soup.find('title')
        if title_tag:
            title_text = title_tag.get_text()
            name_match = re.match(r'^(.+?)\s*(?:\||–|-).*?LinkedIn', title_text)
            if name_match:
                name = name_match.group(1).strip()
        
        if not name:
            meta_title = soup.find('meta', {'property': 'og:title'})
            if meta_title:
                name = meta_title.get('content', '').strip()
        
        # Extract headline/description from meta description
        headline = ""
        meta_desc = soup.find('meta', {'name': 'description'})
        if meta_desc:
            desc_content = meta_desc.get('content', '').strip()
            headline = desc_content
            
        # Try to extract more detailed info from page content
        about = ""
        experience = []
        education = []
        skills = []
        certifications = []
        recent_activity = []
        
        # Look for JSON-LD structured data (sometimes present)
        json_scripts = soup.find_all('script', {'type': 'application/ld+json'})
        for script in json_scripts:
            try:
                data = json.loads(script.string)
                if isinstance(data, dict):
                    if 'jobTitle' in data:
                        headline = data['jobTitle']
                    if 'description' in data:
                        about = data['description']
                    if 'alumniOf' in data:
                        education.append({'school': data['alumniOf'], 'degree': '', 'duration': ''})
                    if 'worksFor' in data:
                        experience.append({'title': headline, 'company': data['worksFor'], 'duration': '', 'description': ''})
            except:
                continue
        
        # Try to fetch recent activity page
        try:
            recent_activity_url = linkedin_url.rstrip('/') + '/recent-activity/all/'
            activity_response = session.get(recent_activity_url, timeout=10)
            if activity_response.status_code == 200:
                activity_soup = BeautifulSoup(activity_response.content, 'html.parser')
                # Look for post content in activity page
                activity_text = activity_soup.get_text()
                # Extract recent posts/activity patterns
                post_patterns = [
                    r'(?i)(posted|shared|commented).*?([A-Z][^.!?]*[.!?])',
                    r'(?i)(wrote|published|announced).*?([A-Z][^.!?]*[.!?])'
                ]
                for pattern in post_patterns:
                    matches = re.findall(pattern, activity_text[:1000])
                    for match in matches[:3]:  # Limit to 3 recent activities
                        if isinstance(match, tuple) and len(match) == 2:
                            recent_activity.append({
                                'type': match[0],
                                'content': match[1].strip(),
                                'date': ''
                            })
        except:
            pass  # Recent activity extraction is optional
        
        # Try to extract from visible text content
        page_text = soup.get_text()
        
        # Extract About section
        about_patterns = [
            r'(?i)about\s*\n\s*([^.]*?(?:\.|$))',
            r'(?i)summary\s*\n\s*([^.]*?(?:\.|$))',
            r'(?i)bio\s*\n\s*([^.]*?(?:\.|$))'
        ]
        for pattern in about_patterns:
            matches = re.findall(pattern, page_text[:3000])
            if matches:
                about = matches[0].strip()
                break
        
        # Enhanced experience extraction
        exp_patterns = [
            r'(?i)(Chief\s+\w+\s+Officer|VP|Vice\s+President|Director|Manager|Senior\s+\w+|Lead\s+\w+|Principal\s+\w+|Head\s+of\s+\w+)[^.]*?(?:at|@)\s+([A-Z][a-zA-Z\s&,.-]+?)(?:\s*\n|\s*•|\s*\||\.)',
            r'(?i)(\w+\s+Engineer|\w+\s+Developer|\w+\s+Analyst|\w+\s+Consultant)[^.]*?(?:at|@)\s+([A-Z][a-zA-Z\s&,.-]+?)(?:\s*\n|\s*•|\s*\||\.)',
            r'(?i)([A-Z][a-zA-Z\s&,.-]+?)\s*(?:at|@)\s+([A-Z][a-zA-Z\s&,.-]+?)(?:\s*\n|\s*•|\s*\||\.)',
        ]
        
        for pattern in exp_patterns:
            matches = re.findall(pattern, page_text[:4000])
            for match in matches[:5]:  # Limit to first 5 matches
                if isinstance(match, tuple) and len(match) == 2:
                    title, company = match
                    # Filter out common false positives
                    if len(title.strip()) > 3 and len(company.strip()) > 2:
                        experience.append({
                            'title': title.strip(),
                            'company': company.strip(),
                            'duration': '',
                            'description': ''
                        })
        
        # Enhanced education extraction
        edu_patterns = [
            r'(?i)([A-Z][a-zA-Z\s]+(?:University|College|Institute|School|Academy))[^.]*?(?:Bachelor|Master|PhD|Degree|Diploma|Certificate)',
            r'(?i)(Bachelor|Master|PhD|Degree)\s+(?:of|in|at)\s+([A-Z][a-zA-Z\s]+)',
            r'(?i)([A-Z][a-zA-Z\s]+(?:University|College|Institute|School))',
        ]
        
        for pattern in edu_patterns:
            matches = re.findall(pattern, page_text[:3000])
            for match in matches[:3]:  # Limit to first 3 matches
                if isinstance(match, tuple):
                    if len(match) == 2:
                        degree, school = match
                        education.append({
                            'school': school.strip(),
                            'degree': degree.strip(),
                            'duration': ''
                        })
                    else:
                        school_name = match[0] if match[0] else ' '.join(match)
                        education.append({
                            'school': school_name.strip(),
                            'degree': '',
                            'duration': ''
                        })
                elif isinstance(match, str) and len(match.strip()) > 5:
                    education.append({
                        'school': match.strip(),
                        'degree': '',
                        'duration': ''
                    })
        
        # Extract certifications and licenses
        cert_patterns = [
            r'(?i)(certified|certification|license|licensed)\s+([A-Z][a-zA-Z\s&,.-]+?)(?:\s*\n|\s*•|\s*\||\.)',
            r'(?i)([A-Z][a-zA-Z\s]+)\s+(Certification|Certificate|License)(?:\s*from\s+([A-Z][a-zA-Z\s&,.-]+?))?',
            r'(?i)(AWS|Azure|Google|Microsoft|Cisco|Oracle|Salesforce|Adobe)\s+([A-Z][a-zA-Z\s&,.-]+?)(?:\s*Certified|\s*Certification)',
        ]
        
        for pattern in cert_patterns:
            matches = re.findall(pattern, page_text[:3000])
            for match in matches[:5]:  # Limit to first 5 matches
                if isinstance(match, tuple):
                    cert_name = ' '.join([part for part in match if part]).strip()
                    if len(cert_name) > 5:
                        certifications.append({
                            'name': cert_name,
                            'issuer': '',
                            'date': ''
                        })
        
        # Enhanced skills extraction
        skill_keywords = [
            'Python', 'JavaScript', 'Java', 'C++', 'React', 'Node.js', 'AWS', 'Azure', 'GCP',
            'Machine Learning', 'AI', 'Data Science', 'Analytics', 'SQL', 'MongoDB', 'Docker',
            'Kubernetes', 'Leadership', 'Management', 'Strategy', 'Marketing', 'Sales', 'Finance',
            'Operations', 'Product Management', 'Project Management', 'Agile', 'Scrum', 'DevOps',
            'TensorFlow', 'PyTorch', 'Tableau', 'Power BI', 'Salesforce', 'HubSpot', 'Slack',
            'Jira', 'Confluence', 'Git', 'Jenkins', 'Terraform', 'Kubernetes', 'Redis', 'PostgreSQL'
        ]
        
        found_skills = []
        for skill in skill_keywords:
            if skill.lower() in page_text.lower() and skill not in found_skills:
                found_skills.append(skill)
                if len(found_skills) >= 15:  # Increased to 15 skills
                    break
        
        skills = found_skills
        
        return {
            'name': name,
            'headline': headline,
            'location': "",
            'about': about,
            'experience': experience,
            'education': education,
            'skills': skills,
            'certifications': certifications,
            'recent_activity': recent_activity,
            'recommendations': [],
            'profile_url': linkedin_url,
            'data_source': 'linkedin_enhanced_basic'
        }
        
    except requests.RequestException as e:
        logging.warning(f"Failed to fetch LinkedIn profile: {e}")
        return create_error_response(linkedin_url, "Could not access profile - may be private or require login")
    except Exception as e:
        logging.error(f"Error parsing LinkedIn profile: {e}")
        return create_error_response(linkedin_url, "Error parsing profile data")

def get_linkedin_username(linkedin_url):
    """Extract username from LinkedIn URL"""
    if not linkedin_url:
        return None
    
    # Extract username from URL like https://www.linkedin.com/in/username
    match = re.search(r'linkedin\.com/in/([^/?]+)', linkedin_url)
    return match.group(1) if match else None