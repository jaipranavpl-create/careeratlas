"""
INDEPENDENT held-out set v2 — 24 SYNTHETIC resumes (8 TXT, 8 DOCX, 8 PDF).

Why v2 exists: holdout.py (v1) was scored once with frozen rules on 2026-12-17 and the parser was
then changed while looking at its errors. v1 is therefore a TUNING set, not a held-out set.

Protocol for v2
  1. Parser/matcher code hashes were recorded in eval/results/FREEZE_holdout_v2.sha256 BEFORE
     this file was written (2026-12-18T06:23Z).
  2. Labels were written by reading each resume, without running the parser on it.
  3. The set is scored ONCE; the first run is the reported result. Any later rule change made
     after looking at v2 errors turns v2 into a tuning set too and must be disclosed.

Provenance: fictional people, written for this evaluation (example.com addresses, invented
numbers). Domains and layouts were chosen to differ from dev/v1: company-first lines, role /
company / date on separate lines, "Since <month>", apostrophe years (Apr'21), ALL-CAPS
entries, prose-only experience, DD/MM and long-form dates of birth, PwBD and EWS candidates,
non-tech professions (nursing, law, pharmacy, hotel, agriculture, physiotherapy, journalism).

Labelling conventions (same as dataset.py)
  skills            taxonomy skills that the text names explicitly or by an obvious alias
                    (ReactJS -> react, MS Excel -> excel, "led a team" -> team management)
  untracked_skills  named skills/tools with no taxonomy entry (reported, not scored)
  degrees           taxonomy degree ids held; qualifications with no taxonomy entry are omitted
  years             union of employment month intervals (end - start), Present = Dec 2026,
                    year-only ranges = Jan..Dec; exact months/12
  govt              official rule as codified: qualification level / required degree, and age
                    limit with OBC +3, SC/ST +5, PwBD +10 (EWS: none). Labelled only when the age
                    is stated and the case is unambiguous.
Known limitation: the same author wrote the resumes and the labels, and has seen the taxonomy
names (not the parser's synonym patterns). This is not a substitute for real, consented resumes.
"""

HOLDOUT_V2 = [
{
"id": "v01", "format": "txt",
"text": """KARTHIK SUBRAMANIAN
Data Engineer · Chennai · karthik.s@example.com · +91 90030 44120

PROFESSIONAL EXPERIENCE
Data Engineer
Tiger Analytics
Sept 2022 to Present
Built batch pipelines in PySpark and Airflow on GCP; modelled warehouse tables in BigQuery.

Analyst
Mu Sigma
Sept 2019 to Aug 2022
Wrote SQL and Python scripts for retail demand dashboards in Tableau.

EDUCATION
M.Sc. Statistics, Loyola College, Chennai - 2019
B.Sc. Mathematics, Madras Christian College - 2017

SKILLS
Python, SQL, PySpark, Apache Airflow, BigQuery, GCP, Tableau, Pandas, Git
""",
"gt": {"skills": ["python", "sql", "gcp", "tableau", "pandas", "git"],
       "untracked_skills": ["pyspark", "airflow", "bigquery"], "degrees": ["msc", "bsc"], "years": 86 / 12,
       "age": None, "category": "General",
       "jobs": [["Data Engineer", "Tiger Analytics"], ["Analyst", "Mu Sigma"]], "certifications": [],
       "relevant_roles": ["Data Engineer", "Data Analyst", "Business Intelligence Developer", "Data Scientist"], "govt": {}},
},
{
"id": "v02", "format": "docx",
"text": """Meera Joseph
Staff Nurse | meera.joseph@example.com | 94470 22310 | Kottayam, Kerala
Date of Birth: 02/05/1999   Category: OBC

I am a registered nurse working as Staff Nurse at Aster Medcity, Kochi since January 2022, handling ICU patients, medication administration and emergency response. Before that I worked as Nursing Intern at Caritas Hospital (Feb 2021 - Dec 2021).

B.Sc Nursing from Government College of Nursing, Kottayam (2020). Registered with Kerala Nursing Council.

Skills - patient care, emergency care, pharmacology, communication, teamwork, BLS
Certification: Basic Life Support (BLS) Provider - American Heart Association
""",
"gt": {"skills": ["patient care", "emergency care", "pharmacology", "communication", "teamwork"],
       "untracked_skills": ["bls"], "degrees": ["bsc_nursing"], "years": 69 / 12, "age": 27, "category": "OBC",
       "jobs": [["Staff Nurse", "Aster Medcity"], ["Nursing Intern", "Caritas Hospital"]],
       "certifications": ["Basic Life Support (BLS) Provider - American Heart Association"],
       "relevant_roles": ["Staff Nurse"],
       "govt": {"g39": True, "g7": True, "g5": False, "g40": False}},
},
{
"id": "v03", "format": "pdf",
"text": """CA Rohit Agarwal
Finance Controller
rohit.agarwal@example.com | +91 98300 55678 | Kolkata

SUMMARY
Chartered Accountant with 12 years across statutory audit, financial reporting and FP&A.

CAREER HISTORY
Finance Controller - Emami Ltd (April 2020 - Present)
- Own monthly close, consolidation under Ind AS/IFRS, budgeting and treasury
- Led a team of 9 accountants; implemented SAP S/4HANA FICO
Senior Manager, Financial Reporting - ITC Limited (July 2017 - March 2020)
Audit Senior - Deloitte Haskins & Sells LLP (Sep 2014 - June 2017)

QUALIFICATIONS
Chartered Accountant (ICAI), May 2014
B.Com (Hons), St. Xavier's College, Kolkata, 2011

CORE SKILLS
IFRS, Financial Reporting, Budgeting, Auditing, Taxation, GST, SAP, Financial Modeling, Team Management, Stakeholder Management
""",
"gt": {"skills": ["ifrs", "budgeting", "auditing", "taxation", "gst", "sap", "financial modeling", "team management", "stakeholder management"],
       "untracked_skills": ["financial reporting", "fp&a", "treasury"], "degrees": ["ca", "bcom"], "years": 145 / 12,
       "age": None, "category": "General",
       "jobs": [["Finance Controller", "Emami Ltd"], ["Senior Manager, Financial Reporting", "ITC Limited"], ["Audit Senior", "Deloitte Haskins & Sells LLP"]],
       "certifications": [],
       "relevant_roles": ["Finance Manager", "Chartered Accountant", "Chief Financial Officer (CFO)", "Financial Analyst"], "govt": {}},
},
{
"id": "v04", "format": "txt",
"text": """Name: Sandeep Yadav
Email: sandeep.yadav@example.com    Mobile: 8960011223
Address: Lucknow, Uttar Pradesh
Age: 23 years    Category: SC

OBJECTIVE: To work as a Graduate Engineer Trainee in a manufacturing company.

ACADEMIC QUALIFICATION
- B.Tech (Mechanical Engineering), AKTU, 2025 - 7.2 CGPA
- Intermediate (PCM), UP Board, 2021 - 78%
- High School, UP Board, 2019 - 85%

INDUSTRIAL TRAINING
Summer Trainee, Tata Motors Lucknow Plant, June 2024 - July 2024
Worked on assembly line quality checks and 5S.

TECHNICAL SKILLS: AutoCAD, SolidWorks, ANSYS, Quality Control, Lean Six Sigma (Yellow Belt), MS Excel
LANGUAGES: Hindi, English
""",
"gt": {"skills": ["autocad", "solidworks", "ansys", "quality control", "lean six sigma", "excel", "hindi", "english"],
       "untracked_skills": ["5s"], "degrees": ["btech_mech", "12th_sci", "10th"], "years": 1 / 12, "age": 23, "category": "SC",
       "jobs": [["Summer Trainee", "Tata Motors Lucknow Plant"]], "certifications": [],
       "relevant_roles": ["Graduate Engineer Trainee (Mechanical)", "Production / Quality Engineer", "Design Engineer (CAD)"],
       "govt": {"g2": True, "g28": True, "g10": True, "g7": True, "g14": False, "g29": False}},
},
{
"id": "v05", "format": "docx",
"text": """ANANYA GHOSH - Product Designer
ananya.ghosh@example.com  |  Bengaluru  |  behance.net/ananyag

EXPERIENCE
Swiggy  |  Product Designer  |  Nov 2023 - Present
Designed checkout flows; ran usability tests with 40+ users; built a Figma design system.
Ola Electric  |  UI/UX Designer  |  Jan 2021 - Oct 2023
Wireframes and prototypes for the rider app in Figma and Adobe XD.

EDUCATION
B.Des in Communication Design, National Institute of Design, 2020

TOOLKIT
Figma · Adobe XD · Illustrator · Photoshop · Wireframing · Prototyping · UX Research · UI Design · Design Systems
""",
"gt": {"skills": ["figma", "adobe xd", "illustrator", "photoshop", "wireframing", "ux research", "ui design"],
       "untracked_skills": ["prototyping", "design systems", "usability testing"], "degrees": ["bdes"], "years": 70 / 12,
       "age": None, "category": "General",
       "jobs": [["Product Designer", "Swiggy"], ["UI/UX Designer", "Ola Electric"]], "certifications": [],
       "relevant_roles": ["Product Designer", "UI/UX Designer", "Graphic Designer"], "govt": {}},
},
{
"id": "v06", "format": "pdf",
"text": """Vikram Iyer
Machine Learning Engineer
vikram.iyer@example.com, Hyderabad

Work
Since March 2023: Machine Learning Engineer, Microsoft India (R&D)
  Fine-tuned transformer models with PyTorch for document understanding; deployed on Azure with Docker and Kubernetes.
2020-2023: Data Scientist, Fractal Analytics
  Built churn and demand forecasting models in Python, scikit-learn and pandas.

Education
M.Tech, Computer Science, IIT Madras, 2020
B.Tech, Electronics and Communication, NIT Warangal, 2018

Publications
"Layout-aware retrieval for scanned invoices", ACL Industry Track 2024

Skills: Python, PyTorch, TensorFlow, NLP, Deep Learning, Machine Learning, Computer Vision, Generative AI, Azure, Docker, Kubernetes, SQL
""",
"gt": {"skills": ["python", "pytorch", "tensorflow", "nlp", "deep learning", "machine learning", "computer vision", "generative ai",
                  "azure", "docker", "kubernetes", "sql", "scikit-learn", "pandas"],
       "untracked_skills": ["transformers"], "degrees": ["mtech", "btech_ece"], "years": 83 / 12, "age": None, "category": "General",
       "jobs": [["Machine Learning Engineer", "Microsoft India (R&D)"], ["Data Scientist", "Fractal Analytics"]], "certifications": [],
       "relevant_roles": ["Machine Learning Engineer", "NLP / Generative AI Engineer", "Data Scientist", "Senior Data Scientist"], "govt": {}},
},
{
"id": "v07", "format": "txt",
"text": """Pooja Sharma
pooja.sharma@example.com / 98110 33445 / New Delhi

HR professional with five years in talent acquisition and HR operations.

Currently HR Executive at Policybazaar (since 08/2022): end-to-end recruitment for tech and sales roles, onboarding, payroll inputs, employee engagement.
Earlier: HR Trainee at Max Life Insurance, 07/2021 - 07/2022.

MBA (Human Resource Management), Symbiosis Institute of Business Management, Pune, 2021
BBA, Delhi University, 2019

Recruitment | Payroll | Employee Relations | HR Analytics | Excel | Communication | Labour Law
""",
"gt": {"skills": ["recruitment", "payroll", "employee relations", "hr analytics", "excel", "communication", "labour law"],
       "untracked_skills": ["onboarding", "employee engagement"], "degrees": ["mba", "bba"], "years": 64 / 12,
       "age": None, "category": "General",
       "jobs": [["HR Executive", "Policybazaar"], ["HR Trainee", "Max Life Insurance"]], "certifications": [],
       "relevant_roles": ["HR Executive", "Talent Acquisition Specialist", "HR Manager"], "govt": {}},
},
{
"id": "v08", "format": "docx",
"text": """MOHAMMED ASIF
Civil Engineer  •  asif.civil@example.com  •  +91 9739012345  •  Mangaluru
DOB: 15-08-1996  |  Category: OBC

WORK HISTORY
Site Engineer - Prestige Group (Bengaluru) - 06/2019 - 03/2023
  Supervised RCC work for 2 residential towers; quantity estimation and billing.
Senior Site Engineer - Shapoorji Pallonji & Co - 04/2023 - till date
  Planning with MS Project; AutoCAD drawings review; site safety.

EDUCATION
B.E. Civil Engineering - NITK Surathkal - 2019
Diploma in Civil Engineering - Karnataka Govt Polytechnic - 2015

SOFTWARE & SKILLS: AutoCAD, STAAD Pro, Revit, Estimation, Site Supervision, Surveying, Project Management
""",
"gt": {"skills": ["autocad", "staad pro", "revit", "estimation", "site supervision", "surveying", "project management"],
       "untracked_skills": ["ms project"], "degrees": ["btech_civil", "diploma_eng"], "years": 89 / 12, "age": 30, "category": "OBC",
       "jobs": [["Site Engineer", "Prestige Group"], ["Senior Site Engineer", "Shapoorji Pallonji & Co"]], "certifications": [],
       "relevant_roles": ["Civil Site Engineer", "Structural Engineer", "Project Manager"],
       "govt": {"g2": True, "g10": True, "g28": True, "g7": True, "g25": False}},
},
{
"id": "v09", "format": "pdf",
"text": """Rajesh Patil
Area Sales Manager - FMCG
rajesh.patil@example.com | 9850012345 | Nagpur

Experience
Area Sales Manager, Hindustan Unilever Ltd. | Apr'21 - Present
- Manage 14 distributors and a team of 22 sales officers across Vidarbha
- Grew territory revenue 18% YoY; trade marketing and CRM rollout
Sales Officer, ITC Ltd. | Jan'17 - Mar'21

Education
MBA (Marketing), Institute of Management Technology Nagpur, 2016
B.Com, RTM Nagpur University, 2014

Skills
Sales, Negotiation, Team Management, CRM, Market Research, Distribution Management, Excel
""",
"gt": {"skills": ["sales", "negotiation", "team management", "crm", "market research", "excel"],
       "untracked_skills": ["distribution management", "trade marketing"], "degrees": ["mba", "bcom"], "years": 118 / 12,
       "age": None, "category": "General",
       "jobs": [["Area Sales Manager", "Hindustan Unilever Ltd."], ["Sales Officer", "ITC Ltd."]], "certifications": [],
       "relevant_roles": ["Area Sales Manager", "Sales Executive", "Marketing Manager"], "govt": {}},
},
{
"id": "v10", "format": "txt",
"text": """Lakshmi Devi K
lakshmi.devi@example.com | 9443012345 | Madurai, Tamil Nadu
Age: 31 | Category: General | Person with Disability (locomotor, 45%)

Profile
Preparing for SSC CGL and TNPSC Group 2. Strong in quantitative aptitude and general awareness.

Education
B.A. English Literature, Madurai Kamaraj University, 2017
Higher Secondary (Arts), State Board, 2014
B.Ed, Tamil Nadu Teachers Education University, 2019

Experience
Primary School Teacher, Sri Vidya Matriculation School, Madurai - June 2019 to May 2024

Skills
Quantitative Aptitude, Reasoning, General Awareness, English, Lesson Planning, Classroom Management
""",
"gt": {"skills": ["quantitative aptitude", "reasoning", "general awareness", "english", "lesson planning", "classroom management"],
       "untracked_skills": [], "degrees": ["ba", "12th_arts", "bed"], "years": 59 / 12, "age": 31, "category": "General",
       "jobs": [["Primary School Teacher", "Sri Vidya Matriculation School"]], "certifications": [],
       "relevant_roles": ["Teacher / Academic Counsellor"],
       "govt": {"g7": True, "g33": True, "g36": True, "g35": False, "g13": True, "g1": True}},
},
{
"id": "v11", "format": "docx",
"text": """Harish Reddy
Embedded Systems Engineer
harish.reddy@example.com | +91 96660 77889 | Hyderabad

PROFESSIONAL EXPERIENCE
Embedded Software Engineer
Bosch Global Software Technologies | Feb 2022 - Present
Developed firmware in Embedded C for ARM Cortex-M microcontrollers; CAN protocol; unit testing with VectorCAST.

Graduate Engineer Trainee
L&T Technology Services | Aug 2020 - Jan 2022
PCB design reviews and IoT sensor prototypes.

EDUCATION
B.Tech in Electronics and Communication Engineering, JNTU Hyderabad, 2020

SKILLS
Embedded C, Microcontrollers, IoT, PCB Design, MATLAB, Circuit Design, Git, Linux

CERTIFICATIONS
ARM Accredited Engineer (AAE)
""",
"gt": {"skills": ["embedded c", "microcontrollers", "iot", "pcb design", "matlab", "circuit design", "git", "linux"],
       "untracked_skills": ["can protocol", "firmware"], "degrees": ["btech_ece"], "years": 75 / 12, "age": None, "category": "General",
       "jobs": [["Embedded Software Engineer", "Bosch Global Software Technologies"], ["Graduate Engineer Trainee", "L&T Technology Services"]],
       "certifications": ["ARM Accredited Engineer (AAE)"],
       "relevant_roles": ["Embedded Systems Engineer", "VLSI Design Engineer", "Electrical Engineer"], "govt": {}},
},
{
"id": "v12", "format": "pdf",
"text": """Adv. Neha Kapoor
Corporate Counsel
neha.kapoor@example.com | Gurugram

Experience
Senior Legal Counsel, Zomato Ltd - May 2022 to Present
Contract drafting and negotiation, regulatory compliance, data-privacy advisory.
Associate, Cyril Amarchand Mangaldas - July 2017 to April 2022
M&A due diligence, corporate law advisory, litigation support.

Education
LL.M. (Corporate Law), National Law University Delhi, 2017
B.A. LL.B. (Hons.), NALSAR University of Law, Hyderabad, 2016

Bar Council of Delhi - enrolled 2016

Skills: Contract Law, Corporate Law, Drafting, Compliance, Litigation, Legal Research, Mergers & Acquisitions, Negotiation
""",
"gt": {"skills": ["contract law", "corporate law", "drafting", "compliance", "litigation", "legal research", "mergers & acquisitions", "negotiation"],
       "untracked_skills": ["data privacy", "due diligence"], "degrees": ["llm", "llb"], "years": 112 / 12, "age": None, "category": "General",
       "jobs": [["Senior Legal Counsel", "Zomato Ltd"], ["Associate", "Cyril Amarchand Mangaldas"]], "certifications": [],
       "relevant_roles": ["Corporate Counsel", "Legal Associate"], "govt": {}},
},
{
"id": "v13", "format": "txt",
"text": """TANVI DESAI
FULL STACK DEVELOPER | AHMEDABAD | tanvi.desai@example.com

WORK EXPERIENCE
SOFTWARE ENGINEER II - INFOSTRETCH SOLUTIONS - 2021 - PRESENT
React, Node.js, Express and MongoDB for a healthcare portal; AWS Lambda; GitHub Actions CI/CD.
SOFTWARE ENGINEER - EINFOCHIPS - 2019 - 2020
Angular front-ends and REST APIs in Node.js.

EDUCATION
MCA - GUJARAT UNIVERSITY - 2019
BCA - GUJARAT UNIVERSITY - 2017

SKILLS
JAVASCRIPT, TYPESCRIPT, REACT, ANGULAR, NODE.JS, EXPRESS, MONGODB, AWS, GIT, CI/CD, REST API, HTML, CSS
""",
"gt": {"skills": ["javascript", "typescript", "react", "angular", "node.js", "express", "mongodb", "aws", "git", "ci/cd", "rest api", "html", "css"],
       "untracked_skills": ["aws lambda", "github actions"], "degrees": ["mca", "bca"], "years": 95 / 12, "age": None, "category": "General",
       "jobs": [["Software Engineer II", "Infostretch Solutions"], ["Software Engineer", "eInfochips"]], "certifications": [],
       "relevant_roles": ["Full Stack Developer", "Frontend Developer", "Backend Developer", "Senior Software Engineer", "Software Development Engineer (SDE-1)"],
       "govt": {}},
},
{
"id": "v14", "format": "docx",
"text": """Suresh Kumar Meena
Pharmacist
Phone: 9414012345 | Email: suresh.meena@example.com | Jaipur, Rajasthan
Date of Birth: 10 January 2000 | Category: ST

Experience
Pharmacist - Apollo Pharmacy, Jaipur - March 2022 - Present
Dispensing, inventory control, patient counselling on dosage.

Qualifications
B.Pharm - Rajasthan University of Health Sciences - 2021
D.Pharm - Govt. Pharmacy College, Ajmer - 2018

Registered Pharmacist, Rajasthan Pharmacy Council

Skills: Pharmacology, Patient Care, Customer Service, Inventory Management, Hindi, English
""",
"gt": {"skills": ["pharmacology", "patient care", "customer service", "hindi", "english"],
       "untracked_skills": ["inventory management"], "degrees": ["bpharm", "dpharm"], "years": 57 / 12, "age": 26, "category": "ST",
       "jobs": [["Pharmacist", "Apollo Pharmacy"]], "certifications": [],
       "relevant_roles": ["Pharmacist", "Medical Representative", "Clinical Research Associate"],
       "govt": {"g40": True, "g7": True, "g39": False, "g5": False}},
},
{
"id": "v15", "format": "pdf",
"text": """Riya Malhotra
Digital Marketing Executive · Chandigarh · riya.malhotra@example.com

EXPERIENCE
Digital Marketing Executive, WebChutney (Jan 2025 - Present)
SEO audits, Google Ads (SEM) campaigns, Instagram and LinkedIn content calendars, Google Analytics reports.
Marketing Intern, Zomato (Jun 2024 - Dec 2024) [6 months]

EDUCATION
BBA, Panjab University, 2024

SKILLS
SEO, SEM, Social Media Marketing, Content Marketing, Google Analytics, Digital Marketing, Canva, Copywriting

CERTIFICATIONS
Google Ads Search Certification
HubSpot Content Marketing Certification
""",
"gt": {"skills": ["seo", "sem", "social media marketing", "content marketing", "google analytics", "digital marketing"],
       "untracked_skills": ["canva", "copywriting", "google ads"], "degrees": ["bba"], "years": 29 / 12, "age": None, "category": "General",
       "jobs": [["Digital Marketing Executive", "WebChutney"], ["Marketing Intern", "Zomato"]],
       "certifications": ["Google Ads Search Certification", "HubSpot Content Marketing Certification"],
       "relevant_roles": ["Digital Marketing Executive", "Content Writer", "Brand Manager"], "govt": {}},
},
{
"id": "v16", "format": "txt",
"text": """Arvind Krishnan
Chief Technology Officer
arvind.k@example.com | Bengaluru | linkedin.com/in/arvindk

20+ years building and scaling engineering organisations.

Chief Technology Officer, Zeta (Directi group) - Jan 2019 - Present
Leads 400+ engineers across payments platform, cloud infrastructure and security; owns tech strategy and board reporting.
VP Engineering, Flipkart - Mar 2013 - Dec 2018
Director of Engineering, Yahoo! India R&D - Jun 2008 - Feb 2013
Senior Software Engineer, Sun Microsystems - Jul 2004 - May 2008

M.Tech, Computer Science, IISc Bangalore, 2004
B.E., Computer Science, College of Engineering Guindy, 2002

Expertise: Strategic Planning, Leadership, Team Management, System Design, AWS, Kubernetes, Stakeholder Management, Business Strategy, Board Management, Fundraising
""",
"gt": {"skills": ["strategic planning", "leadership", "team management", "system design", "aws", "kubernetes", "stakeholder management",
                  "business strategy", "board management", "fundraising"],
       "untracked_skills": [], "degrees": ["mtech", "btech_cse"], "years": 266 / 12, "age": None, "category": "General",
       "jobs": [["Chief Technology Officer", "Zeta (Directi group)"], ["VP Engineering", "Flipkart"],
                ["Director of Engineering", "Yahoo! India R&D"], ["Senior Software Engineer", "Sun Microsystems"]],
       "certifications": [],
       "relevant_roles": ["Chief Technology Officer (CTO)", "Director of Engineering", "Engineering Manager"], "govt": {}},
},
{
"id": "v17", "format": "docx",
"text": """Kevin D'Souza
Hotel Operations | kevin.dsouza@example.com | Goa
Age: 24

Experience
Front Office Associate - Taj Exotica Resort & Spa, Goa - Sep 2023 to Present
Industrial Trainee - The Leela Palace, Bengaluru - Jan 2022 to Jun 2022

Education
Bachelor of Hotel Management (BHM), IHM Goa, 2023

Skills: Hospitality, Customer Service, Communication, Teamwork, Opera PMS, English, Hindi
""",
"gt": {"skills": ["hospitality", "customer service", "communication", "teamwork", "english", "hindi"],
       "untracked_skills": ["opera pms"], "degrees": ["bhm"], "years": 44 / 12, "age": 24, "category": "General",
       "jobs": [["Front Office Associate", "Taj Exotica Resort & Spa"], ["Industrial Trainee", "The Leela Palace"]], "certifications": [],
       "relevant_roles": ["Hotel Operations Trainee", "Customer Support Associate"],
       "govt": {"g7": True, "g12": True, "g29": False, "g14": False}},
},
{
"id": "v18", "format": "pdf",
"text": """Divya Menon | QA Automation Engineer | divya.menon@example.com | Thiruvananthapuram

Work Experience
QA Automation Engineer @ UST - 10/2021 - present
- Selenium WebDriver + Java test framework, API testing with Postman and RestAssured, Jenkins pipelines
Test Engineer @ Tata Elxsi - 07/2019 - 09/2021
- Manual testing, regression suites, defect tracking in JIRA, Agile ceremonies

Education: B.Tech Information Technology, College of Engineering Trivandrum (2019)

Skills: Selenium, Java, Automation Testing, Manual Testing, API Testing, JIRA, Agile, SQL, Git
Certifications: ISTQB Certified Tester Foundation Level (CTFL)
""",
"gt": {"skills": ["selenium", "java", "automation testing", "manual testing", "api testing", "jira", "agile", "sql", "git"],
       "untracked_skills": ["postman", "restassured", "jenkins"], "degrees": ["btech_it"], "years": 88 / 12, "age": None, "category": "General",
       "jobs": [["QA Automation Engineer", "UST"], ["Test Engineer", "Tata Elxsi"]],
       "certifications": ["ISTQB Certified Tester Foundation Level (CTFL)"],
       "relevant_roles": ["QA / Test Engineer"], "govt": {}},
},
{
"id": "v19", "format": "txt",
"text": """Gurpreet Singh
gurpreet.singh@example.com, Ludhiana, Punjab. Age 26, Category: General

Agriculture graduate working on crop advisory and farmer outreach.

Field Officer, Bayer CropScience - Jul 2022 - Present: demo plots, agronomy advisory to 1,200 farmers, dealer sales.
Research Intern, Punjab Agricultural University - Jan 2022 - Jun 2022.

B.Sc (Hons.) Agriculture - Punjab Agricultural University, Ludhiana - 2022

Skills: Agronomy, Research, Sales, Market Research, Communication, Punjabi, Hindi, English
""",
"gt": {"skills": ["agronomy", "research", "sales", "market research", "communication", "hindi", "english"],
       "untracked_skills": ["punjabi"], "degrees": ["bsc_agri"], "years": 58 / 12, "age": 26, "category": "General",
       "jobs": [["Field Officer", "Bayer CropScience"], ["Research Intern", "Punjab Agricultural University"]], "certifications": [],
       "relevant_roles": ["Agri Business Officer", "Sales Executive"],
       "govt": {"g46": True, "g6": True, "g42": True, "g7": True, "g14": False}},
},
{
"id": "v20", "format": "docx",
"text": """Aisha Khan
Writer & Editor
aisha.khan@example.com | Mumbai

Experience
Senior Content Writer - Byju's - Feb 2022 - Present
Long-form explainers, SEO briefs, editing a team of 4 freelance writers.
Correspondent - Hindustan Times - Aug 2018 - Jan 2022
City reporting, interviews, fact-checking.

Education
BA in Journalism and Mass Communication (BJMC), Xavier Institute of Communications, 2018

Skills
Content Writing, Editing, Journalism, SEO, Research, English, Hindi, Urdu
""",
"gt": {"skills": ["content writing", "editing", "journalism", "seo", "research", "english", "hindi"],
       "untracked_skills": ["urdu", "fact-checking"], "degrees": ["bjmc"], "years": 99 / 12, "age": None, "category": "General",
       "jobs": [["Senior Content Writer", "Byju's"], ["Correspondent", "Hindustan Times"]], "certifications": [],
       "relevant_roles": ["Content Writer", "Digital Marketing Executive"], "govt": {}},
},
{
"id": "v21", "format": "pdf",
"text": """Siddharth Rao
Product Manager
siddharth.rao@example.com · Pune

EXPERIENCE
Product Manager, BrowserStack (Apr 2023 - Present)
Own roadmap for test-analytics; PRDs, A/B experiments, Jira backlog, stakeholder management.
Business Analyst, ZS Associates (Jun 2020 - Mar 2023)
SQL and Excel analysis, Power BI dashboards for pharma clients.

EDUCATION
MBA, Indian Institute of Management Indore, 2020
B.Tech, Computer Science and Engineering, VIT Vellore, 2018

SKILLS
Product Management, Agile, Jira, SQL, Excel, Power BI, Data Analysis, Stakeholder Management, Market Research
""",
"gt": {"skills": ["product management", "agile", "jira", "sql", "excel", "power bi", "data analysis", "stakeholder management", "market research"],
       "untracked_skills": ["a/b testing"], "degrees": ["mba", "btech_cse"], "years": 77 / 12, "age": None, "category": "General",
       "jobs": [["Product Manager", "BrowserStack"], ["Business Analyst", "ZS Associates"]], "certifications": [],
       "relevant_roles": ["Product Manager", "Business Analyst", "Project Manager", "Management Consultant"], "govt": {}},
},
{
"id": "v22", "format": "txt",
"text": """Ankit Mishra
Electrical Engineer | ankit.mishra@example.com | 7007012345 | Bhopal
D.O.B. 20/11/1998 | Category: EWS

EXPERIENCE
Assistant Engineer (Electrical), Adani Transmission Ltd, Ahmedabad - August 2021 - Present
  Substation commissioning, protection relay testing, PLC-based SCADA, AutoCAD Electrical drawings.

EDUCATION
B.Tech Electrical & Electronics Engineering, MANIT Bhopal, 2021
GATE 2021 (EE) qualified - AIR 1840

SKILLS
Power Systems, PLC, AutoCAD, MATLAB, Circuit Design, Project Management
""",
"gt": {"skills": ["power systems", "plc", "autocad", "matlab", "circuit design", "project management"],
       "untracked_skills": ["scada"], "degrees": ["btech_eee"], "years": 64 / 12, "age": 28, "category": "EWS",
       "jobs": [["Assistant Engineer (Electrical)", "Adani Transmission Ltd"]], "certifications": [],
       "relevant_roles": ["Electrical Engineer"],
       "govt": {"g2": True, "g28": False, "g10": True, "g25": True, "g14": False}},
},
{
"id": "v23", "format": "docx",
"text": """Dr. Shalini Verma (PT)
Physiotherapist · shalini.verma@example.com · Lucknow

Clinical Experience
Consultant Physiotherapist, Medanta Hospital, Lucknow - Jan 2023 - Present
Physiotherapist, Sahara Hospital - Jul 2020 - Dec 2022

Education
Master of Physiotherapy (Orthopaedics) - MPT, Amity University, 2020
Bachelor of Physiotherapy (BPT), King George's Medical University, 2018

Skills: Patient Care, Diagnosis, Communication, Exercise Therapy, Manual Therapy
""",
"gt": {"skills": ["patient care", "diagnosis", "communication"],
       "untracked_skills": ["exercise therapy", "manual therapy"], "degrees": ["bpt"], "years": 76 / 12, "age": None, "category": "General",
       "jobs": [["Consultant Physiotherapist", "Medanta Hospital"], ["Physiotherapist", "Sahara Hospital"]], "certifications": [],
       "relevant_roles": ["Physiotherapist"], "govt": {}},
},
{
"id": "v24", "format": "pdf",
"text": """Rohan Banerjee
Cybersecurity Analyst
rohan.banerjee@example.com | +91 98311 22334 | Kolkata
Age: 27 | Category: General

EXPERIENCE
Security Analyst (SOC L2) - Wipro Ltd - Dec 2022 - Present
  Monitor SIEM alerts in Splunk, incident triage, vulnerability assessment with Nessus, phishing analysis.
SOC Analyst L1 - TCS - Jul 2021 - Nov 2022

EDUCATION
B.Sc. Computer Science, St. Xavier's College Kolkata, 2021

CERTIFICATIONS
CompTIA Security+
Certified Ethical Hacker (CEH) v12

SKILLS
SIEM, Network Security, Vulnerability Assessment, Ethical Hacking, Linux, Networking, Python
""",
"gt": {"skills": ["siem", "network security", "vulnerability assessment", "ethical hacking", "linux", "networking", "python"],
       "untracked_skills": ["splunk", "nessus"], "degrees": ["bsc_cs"], "years": 64 / 12, "age": 27, "category": "General",
       "jobs": [["Security Analyst (SOC L2)", "Wipro Ltd"], ["SOC Analyst L1", "TCS"]],
       "certifications": ["CompTIA Security+", "Certified Ethical Hacker (CEH) v12"],
       "relevant_roles": ["Cybersecurity Analyst"],
       "govt": {"g14": True, "g27": True, "g7": True, "g31": False, "g25": False}},
},
]
