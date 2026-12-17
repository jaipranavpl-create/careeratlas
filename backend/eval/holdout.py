"""
HELD-OUT synthetic resumes (12). Written AFTER the parser rules were frozen on
dataset.py and scored once; the rules must not be tuned against this file
(if they are, move these into dataset.py and write a fresh hold-out set).

Styles deliberately differ from the development set: no section headings, ALL-CAPS
headings, tables in DOCX, abbreviated years ("2019-21"), "Since 2020", durations in
brackets, two-column style lines, mixed separators.
Same labelling conventions as dataset.py (reference month Dec 2026).
"""

HOLDOUT = [
{
"id": "h01", "format": "txt",
"text": """Nandini Rao | nandini.rao@example.com | 9845500011
Java developer, Bengaluru

Worked as Software Developer with Mindtree Ltd from June 2021 to March 2024 on Spring Boot
microservices, and as Senior Software Developer at LTIMindtree from April 2024 till date.

Studied B.Tech (Computer Science) at BMS College of Engineering, graduated 2021.

Tools: Java, Spring Boot, Hibernate, MySQL, Docker, Jenkins, Git, AWS
""",
"gt": {"skills": ["java", "spring boot", "mysql", "docker", "git", "aws", "system design"],
       "degrees": ["btech_cse"], "years": 5.4, "age": None, "category": "General",
       "jobs": [["Software Developer", "Mindtree Ltd"], ["Senior Software Developer", "LTIMindtree"]],
       "certifications": [], "untracked_skills": ["hibernate", "jenkins"],
       "relevant_roles": ["Java Developer", "Backend Developer", "Senior Software Engineer", "Full Stack Developer"], "govt": {}},
},
{
"id": "h02", "format": "docx",
"text": """MANOJ TIWARI
CIVIL ENGINEER — 6 YEARS

PROFESSIONAL EXPERIENCE
Assistant Engineer | Public Works Department, Madhya Pradesh | 2020 – Present
Site Engineer | Shapoorji Pallonji & Co. Ltd | 2018 – 2020

EDUCATION
M.Tech Structural Engineering | MANIT Bhopal | 2018
B.E. Civil Engineering | RGPV | 2016

SOFTWARE
STAAD Pro, AutoCAD, Revit, MS Project, Primavera
""",
"gt": {"skills": ["staad pro", "autocad", "revit"],
       "degrees": ["mtech", "btech_civil"], "years": 8.9, "age": None, "category": "General",
       "jobs": [["Assistant Engineer", "Public Works Department, Madhya Pradesh"], ["Site Engineer", "Shapoorji Pallonji & Co. Ltd"]],
       "certifications": [], "untracked_skills": ["ms project", "primavera"],
       "relevant_roles": ["Structural Engineer", "Civil Site Engineer", "Design Engineer (CAD)"], "govt": {}},
},
{
"id": "h03", "format": "pdf",
"text": """Fatima Sheikh
Data Analyst · Hyderabad · fatima.sheikh@example.com

Since Jan 2023: Business Analyst, Genpact
Jul 2021 - Dec 2022: MIS Executive, Karvy Data Management Services

Qualification: MBA (Business Analytics), Osmania University, 2021; B.Com, 2019

Power BI | SQL | Excel | Python | Tableau | Statistics | Stakeholder Management
""",
"gt": {"skills": ["power bi", "sql", "excel", "python", "tableau", "statistics", "stakeholder management"],
       "degrees": ["mba", "bcom"], "years": 5.3, "age": None, "category": "General",
       "jobs": [["Business Analyst", "Genpact"], ["MIS Executive", "Karvy Data Management Services"]],
       "certifications": [], "untracked_skills": ["mis"],
       "relevant_roles": ["Business Analyst", "Data Analyst", "Business Intelligence Developer", "Financial Analyst"], "govt": {}},
},
{
"id": "h04", "format": "txt",
"text": """Deepak Chauhan
DOB 05.11.1999 | OBC | deepak.c@example.com

ACADEMICS
B.Sc (PCM) - HNB Garhwal University - 2020 - 68%
12th (Science) - UK Board - 2017
10th - UK Board - 2015

Currently preparing for SSC CGL & banking exams. Strong in quantitative aptitude and reasoning.
Typing speed 40 wpm (Hindi & English). Computer basics: MS Office, Excel.
""",
"gt": {"skills": ["quantitative aptitude", "reasoning", "hindi", "english", "excel"],
       "degrees": ["bsc", "12th_sci", "10th"], "years": 0.0, "age": 27, "category": "OBC",
       "jobs": [], "certifications": [], "untracked_skills": ["typing", "ms office"],
       "relevant_roles": ["Customer Support Associate", "Management Trainee", "Data Analyst"],
       "govt": {"g7": True, "g13": True, "g12": True, "g3": False, "g29": False, "g14": False}},
},
{
"id": "h05", "format": "docx",
"text": """Dr. Kavitha Ramesh, BDS
Dental Surgeon
kavitha.r@example.com | Chennai | Age: 28 | Category: General

Clinical Experience
Associate Dentist, Clove Dental — Aug 2022 to present
House Surgeon, Saveetha Dental College — 2021-22

Education
BDS, Saveetha Dental College, 2021

Skills
Diagnosis, Patient care, Root canal treatment, Communication
""",
"gt": {"skills": ["diagnosis", "patient care", "communication"],
       "degrees": ["bds"], "years": 5.9, "age": 28, "category": "General",
       "jobs": [["Associate Dentist", "Clove Dental"], ["House Surgeon", "Saveetha Dental College"]],
       "certifications": [], "untracked_skills": ["root canal treatment"],
       "relevant_roles": ["Dental Surgeon", "Medical Officer / Resident Doctor"],
       "govt": {"g7": True, "g5": False, "g39": False}},
},
{
"id": "h06", "format": "pdf",
"text": """ABHISHEK NAIR
MACHINE LEARNING ENGINEER

EXPERIENCE
ML ENGINEER, SARVAM AI (MAR 2024 – PRESENT)
Fine-tuned LLMs, built RAG pipelines with LangChain; PyTorch, Hugging Face
DATA SCIENTIST, TIGER ANALYTICS (JUL 2021 – FEB 2024)

EDUCATION
B.TECH, ARTIFICIAL INTELLIGENCE AND DATA SCIENCE, AMRITA SCHOOL OF ENGINEERING, 2021

SKILLS
PYTHON, PYTORCH, NLP, GENERATIVE AI, DEEP LEARNING, MACHINE LEARNING, DOCKER, SQL

CERTIFICATIONS
DEEPLEARNING.AI GENERATIVE AI WITH LLMS (COURSERA)
""",
"gt": {"skills": ["python", "pytorch", "nlp", "generative ai", "deep learning", "machine learning", "docker", "sql"],
       "degrees": ["btech_aids"], "years": 5.3, "age": None, "category": "General",
       "jobs": [["ML Engineer", "Sarvam AI"], ["Data Scientist", "Tiger Analytics"]],
       "certifications": ["DEEPLEARNING.AI GENERATIVE AI WITH LLMS (COURSERA)"], "untracked_skills": ["langchain", "rag", "hugging face"],
       "relevant_roles": ["Machine Learning Engineer", "NLP / Generative AI Engineer", "Data Scientist", "Senior Data Scientist"], "govt": {}},
},
{
"id": "h07", "format": "docx",
"text": """Rekha Menon
Accounts Executive, Kochi
rekha.m@example.com

Employment
Accounts Executive (3 yrs) - Malabar Gold & Diamonds - 2023 to now
Accounts Assistant - Joyalukkas India Pvt Ltd - 2021 to 2022

Education
M.Com, University of Calicut, 2021
B.Com (Computer Applications), 2019

Skills
Tally ERP, GST filing, TDS, Bank reconciliation, Excel, Accounting
""",
"gt": {"skills": ["tally", "gst", "excel", "accounting", "taxation"],
       "degrees": ["mcom", "bcom"], "years": 5.8, "age": None, "category": "General",
       "jobs": [["Accounts Executive", "Malabar Gold & Diamonds"], ["Accounts Assistant", "Joyalukkas India Pvt Ltd"]],
       "certifications": [], "untracked_skills": ["tds", "bank reconciliation"],
       "relevant_roles": ["Accountant", "Audit Associate", "Financial Analyst"], "govt": {}},
},
{
"id": "h08", "format": "txt",
"text": """Sanjay Pillai — Plant Head
sanjay.pillai@example.com

Summary: 17 yrs in automotive manufacturing; lean, TPM, P&L ownership.

2015-Present   Plant Head, Sundram Fasteners Ltd, Hosur
2009-2014      Production Manager, TVS Motor Company
2007-2008      Graduate Engineer Trainee, Ashok Leyland

B.E. (Mechanical) — Anna University — 2007
Certified Six Sigma Black Belt (ASQ)

Lean Six Sigma, Manufacturing, Quality Control, Operations Management, P&L Management, Leadership
""",
"gt": {"skills": ["lean six sigma", "manufacturing", "quality control", "operations management", "p&l management", "leadership"],
       "degrees": ["btech_mech"], "years": 19.8, "age": None, "category": "General",
       "jobs": [["Plant Head", "Sundram Fasteners Ltd"], ["Production Manager", "TVS Motor Company"], ["Graduate Engineer Trainee", "Ashok Leyland"]],
       "certifications": ["Certified Six Sigma Black Belt (ASQ)"], "untracked_skills": ["tpm"],
       "relevant_roles": ["Plant Manager", "Operations Manager", "General Manager", "Production / Quality Engineer", "Chief Operating Officer (COO)"], "govt": {}},
},
{
"id": "h09", "format": "pdf",
"text": """Ishita Banerjee
Graphic & Brand Designer
Kolkata · ishita.design@example.com

Freelance Graphic Designer, self-employed, 2022 - present
Junior Designer, Ogilvy India, Jun 2020 - Dec 2021

BFA? No — B.Des Communication Design, Srishti Institute, 2020

Photoshop · Illustrator · Figma · Branding · Video Editing · After Effects
""",
"gt": {"skills": ["photoshop", "illustrator", "figma", "branding", "video editing"],
       "degrees": ["bdes"], "years": 6.4, "age": None, "category": "General",
       "jobs": [["Freelance Graphic Designer", "self-employed"], ["Junior Designer", "Ogilvy India"]],
       "certifications": [], "untracked_skills": ["after effects"],
       "relevant_roles": ["Graphic Designer", "UI/UX Designer", "Brand Manager"], "govt": {}},
},
{
"id": "h10", "format": "txt",
"text": """Mohit Saini
Age: 23    Category: ST    PwD: No
mohit.saini@example.com

Diploma in Mechanical Engineering (2023), Govt. Polytechnic Jaipur
Class 10, RBSE (2020)

Trainee Technician, Maruti Suzuki India Ltd, Gurugram, Aug 2023 - Feb 2025
CNC operation, preventive maintenance, quality checks

AutoCAD, Manufacturing, Quality Control
""",
"gt": {"skills": ["autocad", "manufacturing", "quality control"],
       "degrees": ["diploma_eng", "10th"], "years": 1.5, "age": 23, "category": "ST",
       "jobs": [["Trainee Technician", "Maruti Suzuki India Ltd"]],
       "certifications": [], "untracked_skills": ["cnc operation", "preventive maintenance"],
       "relevant_roles": ["Production / Quality Engineer", "Graduate Engineer Trainee (Mechanical)", "Design Engineer (CAD)"],
       "govt": {"g10": True, "g23": True, "g24": True, "g7": False}},
},
{
"id": "h11", "format": "docx",
"text": """Arvind Krishnan
Head of Talent | arvind.k@example.com

Career
Head - Talent Acquisition, Byju's (Think & Learn Pvt Ltd), Apr 2020 - Mar 2023
Senior Recruiter, Randstad India, Feb 2016 - Mar 2020
HR Manager, Ramco Systems, Apr 2023 - Present

Education
MBA (HR), XLRI Jamshedpur, 2015

Recruitment, Stakeholder Management, HR Analytics, Employee Relations, Leadership, Performance Management
""",
"gt": {"skills": ["recruitment", "stakeholder management", "hr analytics", "employee relations", "leadership", "performance management"],
       "degrees": ["mba"], "years": 10.7, "age": None, "category": "General",
       "jobs": [["Head - Talent Acquisition", "Think & Learn Pvt Ltd"], ["Senior Recruiter", "Randstad India"], ["HR Manager", "Ramco Systems"]],
       "certifications": [], "untracked_skills": [],
       "relevant_roles": ["HR Manager", "Talent Acquisition Specialist", "HR Executive"], "govt": {}},
},
{
"id": "h12", "format": "pdf",
"text": """Lalitha Gowda
Kannada / English Teacher, Mysuru
Age 34, Category OBC, lalitha.g@example.com

Teaching: PRT, Kendriya Vidyalaya Mysuru (contract), 2017 - 2019;
Primary Teacher, Sri Aurobindo Vidyamandir, 2019 - Present

Qualifications: D.El.Ed (2016), B.A. Kannada (2015), Karnataka TET qualified

Classroom management, Lesson planning, English, Communication
""",
"gt": {"skills": ["classroom management", "lesson planning", "english", "communication"],
       "degrees": ["deled", "ba"], "years": 9.9, "age": 34, "category": "OBC",
       "jobs": [["PRT", "Kendriya Vidyalaya Mysuru"], ["Primary Teacher", "Sri Aurobindo Vidyamandir"]],
       "certifications": ["Karnataka TET qualified"], "untracked_skills": ["kannada"],
       "relevant_roles": ["Teacher / Academic Counsellor", "Content Writer"],
       "govt": {"g37": False, "g36": False, "g33": True}},
},
]
