// ============================================================================
// TalentLens AI — demo data
// NOTE: All job openings, salaries and vacancy numbers are SAMPLE DATA for the
// project demo. Government eligibility rules are simplified approximations of
// typical notifications — always verify with the official notification.
// ============================================================================

// ---------------------------------------------------------------- SKILLS ----
// canonical skill -> synonyms (matched as whole words, case-insensitive)
const SKILLS = {
  "python": ["python"], "java": ["java", "core java", "j2ee"], "javascript": ["javascript", "es6", "js"],
  "typescript": ["typescript"], "c++": ["c\\+\\+", "cpp"], "c": ["c programming", "c language", "c(?=\\s*[,|/])"], "c#": ["c#", "\\.net", "dotnet", "asp\\.net"],
  "go": ["golang"], "kotlin": ["kotlin"], "swift": ["swift"], "r": ["r programming", "rstudio"],
  "html": ["html", "html5"], "css": ["css", "css3", "tailwind", "bootstrap", "sass"],
  "react": ["react", "reactjs", "react\\.js", "next\\.js", "nextjs", "redux"], "angular": ["angular", "angularjs"], "vue": ["vue", "vuejs", "vue\\.js"],
  "node.js": ["node", "nodejs", "node\\.js"], "express": ["express", "expressjs"], "django": ["django"], "flask": ["flask"], "fastapi": ["fastapi"],
  "spring boot": ["spring boot", "springboot", "spring"], "rest api": ["rest api", "restful", "rest apis", "api development"],
  "sql": ["sql", "t-sql", "pl/sql"], "mysql": ["mysql"], "postgresql": ["postgresql", "postgres"], "mongodb": ["mongodb", "mongo"],
  "git": ["git", "github", "gitlab"], "linux": ["linux", "unix", "shell scripting", "bash"],
  "aws": ["aws", "amazon web services", "ec2", "s3", "lambda"], "azure": ["azure"], "gcp": ["gcp", "google cloud"],
  "docker": ["docker", "containers"], "kubernetes": ["kubernetes", "k8s"], "ci/cd": ["ci/cd", "jenkins", "github actions", "devops pipelines"], "terraform": ["terraform"],
  "machine learning": ["machine learning", "ml"], "deep learning": ["deep learning", "neural networks", "cnn", "rnn"], "nlp": ["nlp", "natural language processing", "spacy", "bert", "transformers"],
  "computer vision": ["computer vision", "opencv", "image processing"], "tensorflow": ["tensorflow", "keras"], "pytorch": ["pytorch"], "scikit-learn": ["scikit-learn", "sklearn"],
  "generative ai": ["generative ai", "genai", "llm", "llms", "prompt engineering", "langchain"],
  "pandas": ["pandas", "numpy"], "statistics": ["statistics", "statistical analysis", "hypothesis testing", "regression"],
  "excel": ["excel", "ms excel", "advanced excel", "vlookup", "pivot tables"], "power bi": ["power bi", "powerbi"], "tableau": ["tableau"],
  "data analysis": ["data analysis", "data analytics", "analytics"], "big data": ["big data", "hadoop", "spark", "pyspark"],
  "android": ["android"], "flutter": ["flutter", "dart"], "react native": ["react native"],
  "figma": ["figma"], "adobe xd": ["adobe xd"], "photoshop": ["photoshop"], "illustrator": ["illustrator"], "ui design": ["ui design", "user interface", "ui/ux", "ui"], "ux research": ["ux research", "user research", "usability testing", "ux"], "wireframing": ["wireframing", "wireframes", "prototyping"],
  "manual testing": ["manual testing", "test cases"], "automation testing": ["automation testing", "test automation"], "selenium": ["selenium"], "api testing": ["api testing", "postman"], "jira": ["jira"], "agile": ["agile", "scrum", "kanban"],
  "network security": ["network security", "firewalls", "firewall"], "ethical hacking": ["ethical hacking", "penetration testing", "pentesting"], "siem": ["siem", "splunk"], "vulnerability assessment": ["vulnerability assessment", "vapt"], "networking": ["networking", "tcp/ip", "ccna", "computer networks"],
  "dbms": ["dbms", "database management"], "data structures": ["data structures", "dsa", "algorithms"], "system design": ["system design", "microservices", "distributed systems"],
  "accounting": ["accounting", "bookkeeping", "accounts"], "tally": ["tally", "tally erp"], "gst": ["gst"], "taxation": ["taxation", "income tax", "direct tax", "indirect tax"],
  "auditing": ["auditing", "audit", "statutory audit", "internal audit"], "financial analysis": ["financial analysis", "financial statements"], "financial modeling": ["financial modeling", "financial modelling", "valuation", "dcf"],
  "ifrs": ["ifrs", "ind as"], "budgeting": ["budgeting", "forecasting", "budget"], "sap": ["sap", "sap fico", "erp"], "banking": ["banking", "retail banking", "loans", "kyc"],
  "seo": ["seo", "search engine optimization"], "sem": ["sem", "google ads", "ppc"], "social media marketing": ["social media marketing", "social media", "instagram marketing"], "content marketing": ["content marketing", "content strategy"],
  "google analytics": ["google analytics", "ga4"], "digital marketing": ["digital marketing", "online marketing"], "branding": ["branding", "brand management"], "market research": ["market research", "consumer insights"],
  "sales": ["sales", "business development", "b2b sales", "b2c sales", "lead generation"], "crm": ["crm", "salesforce", "hubspot"], "negotiation": ["negotiation"], "customer service": ["customer service", "customer support", "client servicing"],
  "recruitment": ["recruitment", "talent acquisition", "hiring", "sourcing"], "payroll": ["payroll"], "employee relations": ["employee relations", "employee engagement"], "performance management": ["performance management", "appraisals"], "hr analytics": ["hr analytics"], "labour law": ["labour law", "labor law"],
  "leadership": ["leadership", "led a team", "team lead"], "team management": ["team management", "people management", "managed a team"], "strategic planning": ["strategic planning", "strategy"], "stakeholder management": ["stakeholder management", "stakeholders"],
  "p&l management": ["p&l", "profit and loss", "p&l management"], "business strategy": ["business strategy", "corporate strategy"], "operations management": ["operations management", "operations"], "project management": ["project management", "pmp", "prince2"],
  "product management": ["product management", "product roadmap", "product strategy"], "supply chain": ["supply chain", "logistics", "procurement", "inventory management"], "change management": ["change management"], "mergers & acquisitions": ["m&a", "mergers", "acquisitions"],
  "fundraising": ["fundraising", "investor relations"], "board management": ["board management", "board of directors", "corporate governance"],
  "autocad": ["autocad"], "solidworks": ["solidworks"], "catia": ["catia"], "ansys": ["ansys", "fea", "finite element"], "manufacturing": ["manufacturing", "production"], "lean six sigma": ["lean six sigma", "six sigma", "lean", "kaizen"], "quality control": ["quality control", "quality assurance", "qc", "qa"],
  "staad pro": ["staad pro", "staad"], "revit": ["revit", "bim"], "site supervision": ["site supervision", "site execution", "site engineer"], "estimation": ["estimation", "quantity surveying", "boq"], "surveying": ["surveying", "total station"],
  "plc": ["plc", "scada"], "power systems": ["power systems", "power distribution", "electrical maintenance"], "circuit design": ["circuit design", "circuits", "analog electronics"], "matlab": ["matlab", "simulink"],
  "embedded c": ["embedded c", "embedded systems", "embedded"], "microcontrollers": ["microcontrollers", "arduino", "8051", "arm", "raspberry pi"], "iot": ["iot", "internet of things"], "vlsi": ["vlsi", "verilog", "vhdl", "fpga"], "pcb design": ["pcb design", "pcb"],
  "patient care": ["patient care", "nursing care", "patient management"], "clinical research": ["clinical research", "clinical trials", "gcp"], "pharmacology": ["pharmacology", "drug dispensing", "pharmacy"], "diagnosis": ["diagnosis", "clinical diagnosis", "opd"], "emergency care": ["emergency care", "icu", "bls", "acls"],
  "legal research": ["legal research"], "drafting": ["drafting", "legal drafting"], "contract law": ["contract law", "contracts"], "litigation": ["litigation", "court"], "compliance": ["compliance", "regulatory"], "corporate law": ["corporate law", "company law"],
  "lesson planning": ["lesson planning", "lesson plans"], "classroom management": ["classroom management", "teaching"], "curriculum development": ["curriculum development", "curriculum"],
  "content writing": ["content writing", "copywriting", "blogging", "writing"], "editing": ["editing", "proofreading"], "journalism": ["journalism", "reporting"], "video editing": ["video editing", "premiere pro", "after effects"],
  "communication": ["communication", "communication skills", "verbal", "written communication"], "teamwork": ["teamwork", "team player", "collaboration"], "problem solving": ["problem solving", "problem-solving", "analytical skills"], "presentation": ["presentation", "public speaking"], "time management": ["time management"],
  "quantitative aptitude": ["quantitative aptitude", "aptitude", "mathematics"], "reasoning": ["reasoning", "logical reasoning"], "general awareness": ["general awareness", "general knowledge", "gk"], "current affairs": ["current affairs"], "english": ["english"], "hindi": ["hindi"],
  "hospitality": ["hospitality", "front office", "food and beverage", "housekeeping"], "architecture design": ["architectural design", "architecture", "sketchup", "3ds max"], "physical fitness": ["physical fitness", "sports", "ncc", "athletics"],
  "research": ["research", "publications", "research paper"], "agronomy": ["agronomy", "crop science", "soil science", "horticulture"], "chemistry lab": ["laboratory", "lab techniques", "hplc", "titration"],
};

// related-skill families: a missing skill earns partial credit when the
// candidate has a sibling skill (approximates semantic similarity)
const FAMILIES = [
  ["react", "angular", "vue", "html", "css", "javascript", "typescript"],
  ["node.js", "express", "django", "flask", "fastapi", "spring boot", "rest api"],
  ["python", "java", "c++", "c", "c#", "go", "javascript", "kotlin"],
  ["machine learning", "deep learning", "tensorflow", "pytorch", "scikit-learn", "nlp", "computer vision", "generative ai"],
  ["sql", "mysql", "postgresql", "mongodb", "dbms"],
  ["excel", "power bi", "tableau", "data analysis", "pandas", "statistics"],
  ["aws", "azure", "gcp", "docker", "kubernetes", "ci/cd", "terraform", "linux"],
  ["android", "kotlin", "swift", "flutter", "react native"],
  ["figma", "adobe xd", "ui design", "ux research", "wireframing", "photoshop", "illustrator"],
  ["manual testing", "automation testing", "selenium", "api testing", "jira"],
  ["network security", "ethical hacking", "siem", "vulnerability assessment", "networking"],
  ["accounting", "tally", "gst", "taxation", "auditing", "ifrs", "sap"],
  ["financial analysis", "financial modeling", "budgeting", "excel", "banking"],
  ["seo", "sem", "social media marketing", "content marketing", "google analytics", "digital marketing", "branding", "market research"],
  ["sales", "crm", "negotiation", "customer service", "market research"],
  ["recruitment", "payroll", "employee relations", "performance management", "hr analytics", "labour law"],
  ["leadership", "team management", "strategic planning", "stakeholder management", "p&l management", "business strategy", "operations management", "change management", "board management"],
  ["project management", "product management", "agile", "jira", "stakeholder management"],
  ["autocad", "solidworks", "catia", "ansys", "manufacturing", "lean six sigma", "quality control"],
  ["autocad", "staad pro", "revit", "site supervision", "estimation", "surveying"],
  ["plc", "power systems", "circuit design", "matlab"],
  ["embedded c", "microcontrollers", "iot", "vlsi", "pcb design", "circuit design"],
  ["patient care", "clinical research", "pharmacology", "diagnosis", "emergency care"],
  ["legal research", "drafting", "contract law", "litigation", "compliance", "corporate law"],
  ["lesson planning", "classroom management", "curriculum development"],
  ["content writing", "editing", "journalism", "content marketing", "video editing"],
  ["quantitative aptitude", "reasoning", "general awareness", "current affairs", "english"],
  ["communication", "teamwork", "presentation", "problem solving", "time management"],
];

// --------------------------------------------------------------- DEGREES ----
// level: 1 = 10th, 2 = 12th/ITI, 2.5 = Diploma, 3 = UG, 4 = PG/CA, 5 = PhD
const DEGREES = [
  { id: "10th", name: "10th (SSC / Matriculation)", level: 1, group: "School" },
  { id: "12th_sci", name: "12th Science (PCM / PCB)", level: 2, group: "School" },
  { id: "12th_com", name: "12th Commerce", level: 2, group: "School" },
  { id: "12th_arts", name: "12th Arts / Humanities", level: 2, group: "School" },
  { id: "iti", name: "ITI (Industrial Training)", level: 2, group: "Diploma / Vocational" },
  { id: "diploma_eng", name: "Diploma in Engineering (Polytechnic)", level: 2.5, group: "Diploma / Vocational" },
  { id: "deled", name: "D.El.Ed / D.Ed (Teaching Diploma)", level: 2.5, group: "Diploma / Vocational" },
  { id: "dpharm", name: "D.Pharm", level: 2.5, group: "Diploma / Vocational" },
  { id: "btech_cse", name: "B.Tech / B.E. Computer Science", level: 3, group: "Engineering" },
  { id: "btech_it", name: "B.Tech / B.E. Information Technology", level: 3, group: "Engineering" },
  { id: "btech_aids", name: "B.Tech AI & Data Science", level: 3, group: "Engineering" },
  { id: "btech_ece", name: "B.Tech / B.E. Electronics & Communication", level: 3, group: "Engineering" },
  { id: "btech_eee", name: "B.Tech / B.E. Electrical (EEE)", level: 3, group: "Engineering" },
  { id: "btech_mech", name: "B.Tech / B.E. Mechanical", level: 3, group: "Engineering" },
  { id: "btech_civil", name: "B.Tech / B.E. Civil", level: 3, group: "Engineering" },
  { id: "btech_chem", name: "B.Tech / B.E. Chemical", level: 3, group: "Engineering" },
  { id: "btech_aero", name: "B.Tech / B.E. Aeronautical", level: 3, group: "Engineering" },
  { id: "barch", name: "B.Arch (Architecture)", level: 3, group: "Engineering" },
  { id: "bca", name: "BCA (Computer Applications)", level: 3, group: "Computer Applications" },
  { id: "bsc_cs", name: "B.Sc Computer Science / IT", level: 3, group: "Science" },
  { id: "bsc", name: "B.Sc (Maths / Physics / Chemistry / Statistics)", level: 3, group: "Science" },
  { id: "bsc_agri", name: "B.Sc Agriculture", level: 3, group: "Science" },
  { id: "bsc_nursing", name: "B.Sc Nursing", level: 3, group: "Medical & Health" },
  { id: "mbbs", name: "MBBS", level: 3.5, group: "Medical & Health" },
  { id: "bds", name: "BDS (Dental)", level: 3.5, group: "Medical & Health" },
  { id: "bpharm", name: "B.Pharm", level: 3, group: "Medical & Health" },
  { id: "bpt", name: "BPT (Physiotherapy)", level: 3, group: "Medical & Health" },
  { id: "bcom", name: "B.Com", level: 3, group: "Commerce & Management" },
  { id: "bba", name: "BBA / BMS", level: 3, group: "Commerce & Management" },
  { id: "ba", name: "BA (Arts / Humanities)", level: 3, group: "Arts & Humanities" },
  { id: "bjmc", name: "BJMC / BA Mass Communication", level: 3, group: "Arts & Humanities" },
  { id: "bdes", name: "B.Des (Design)", level: 3, group: "Arts & Humanities" },
  { id: "bhm", name: "BHM (Hotel Management)", level: 3, group: "Commerce & Management" },
  { id: "llb", name: "LLB / BA LLB (Law)", level: 3, group: "Law" },
  { id: "bed", name: "B.Ed (Education)", level: 3, group: "Education" },
  { id: "mtech", name: "M.Tech / M.E.", level: 4, group: "Postgraduate" },
  { id: "mca", name: "MCA", level: 4, group: "Postgraduate" },
  { id: "msc", name: "M.Sc", level: 4, group: "Postgraduate" },
  { id: "mcom", name: "M.Com", level: 4, group: "Postgraduate" },
  { id: "mba", name: "MBA / PGDM", level: 4, group: "Postgraduate" },
  { id: "ma", name: "MA", level: 4, group: "Postgraduate" },
  { id: "llm", name: "LLM", level: 4, group: "Postgraduate" },
  { id: "md", name: "MD / MS (Medicine)", level: 4.5, group: "Postgraduate" },
  { id: "ca", name: "CA (Chartered Accountant)", level: 4, group: "Professional" },
  { id: "cs", name: "CS (Company Secretary)", level: 4, group: "Professional" },
  { id: "cma", name: "CMA (Cost & Management Accountant)", level: 4, group: "Professional" },
  { id: "phd", name: "Ph.D", level: 5, group: "Doctorate" },
];

// degree groups used by job templates
const DG = {
  CS: ["btech_cse", "btech_it", "btech_aids", "bca", "bsc_cs", "mca", "mtech", "btech_ece"],
  DATA: ["btech_cse", "btech_it", "btech_aids", "bsc", "bsc_cs", "msc", "mca", "mtech", "bca", "phd"],
  ENG_ALL: ["btech_cse", "btech_it", "btech_aids", "btech_ece", "btech_eee", "btech_mech", "btech_civil", "btech_chem", "btech_aero", "mtech"],
  MECH: ["btech_mech", "btech_aero", "diploma_eng", "mtech"], CIVIL: ["btech_civil", "diploma_eng", "mtech"],
  ELEC: ["btech_eee", "btech_ece", "diploma_eng", "mtech"], ECE: ["btech_ece", "btech_eee", "mtech"],
  MGMT: ["mba", "bba"], COMM: ["bcom", "mcom", "ca", "cma", "mba", "bba"], FIN: ["ca", "cma", "mba", "mcom", "bcom"],
  ARTS: ["ba", "ma", "bjmc"], DESIGN: ["bdes", "barch", "bca", "btech_cse"],
};

// ------------------------------------------------------------- COMPANIES ----
// Sample MNC / large employers (monogram colours only, no logos)
const COMPANIES = {
  google: { name: "Google", hq: "Bengaluru / Hyderabad", color: "#4285F4", sector: "Technology" },
  microsoft: { name: "Microsoft", hq: "Hyderabad / Bengaluru", color: "#00A4EF", sector: "Technology" },
  amazon: { name: "Amazon", hq: "Bengaluru / Chennai", color: "#FF9900", sector: "Technology & E-commerce" },
  tcs: { name: "Tata Consultancy Services", hq: "Mumbai / Chennai / Pune", color: "#1F3C88", sector: "IT Services" },
  infosys: { name: "Infosys", hq: "Bengaluru / Mysuru", color: "#007CC3", sector: "IT Services" },
  wipro: { name: "Wipro", hq: "Bengaluru", color: "#3B1E6D", sector: "IT Services" },
  accenture: { name: "Accenture", hq: "Bengaluru / Pune / Gurugram", color: "#A100FF", sector: "Consulting & IT" },
  ibm: { name: "IBM", hq: "Bengaluru / Pune", color: "#1F70C1", sector: "Technology" },
  cognizant: { name: "Cognizant", hq: "Chennai / Hyderabad", color: "#0033A1", sector: "IT Services" },
  hcl: { name: "HCLTech", hq: "Noida / Chennai", color: "#0072BC", sector: "IT Services" },
  capgemini: { name: "Capgemini", hq: "Mumbai / Bengaluru", color: "#0070AD", sector: "Consulting & IT" },
  techm: { name: "Tech Mahindra", hq: "Pune / Hyderabad", color: "#E31837", sector: "IT Services" },
  oracle: { name: "Oracle", hq: "Bengaluru / Hyderabad", color: "#C74634", sector: "Technology" },
  sap: { name: "SAP Labs", hq: "Bengaluru", color: "#0FAAFF", sector: "Enterprise Software" },
  adobe: { name: "Adobe", hq: "Noida / Bengaluru", color: "#EB1000", sector: "Software" },
  cisco: { name: "Cisco", hq: "Bengaluru", color: "#049FD9", sector: "Networking" },
  intel: { name: "Intel", hq: "Bengaluru", color: "#0071C5", sector: "Semiconductors" },
  qualcomm: { name: "Qualcomm", hq: "Hyderabad / Bengaluru", color: "#3253DC", sector: "Semiconductors" },
  deloitte: { name: "Deloitte", hq: "Mumbai / Hyderabad / Gurugram", color: "#26890D", sector: "Consulting & Audit" },
  pwc: { name: "PwC", hq: "Kolkata / Mumbai", color: "#D04A02", sector: "Consulting & Audit" },
  ey: { name: "EY", hq: "Gurugram / Bengaluru", color: "#C9A800", sector: "Consulting & Audit" },
  kpmg: { name: "KPMG", hq: "Mumbai / Gurugram", color: "#00338D", sector: "Consulting & Audit" },
  gs: { name: "Goldman Sachs", hq: "Bengaluru", color: "#6F9FD8", sector: "Investment Banking" },
  jpm: { name: "JPMorgan Chase", hq: "Mumbai / Bengaluru", color: "#5A4A42", sector: "Banking" },
  hdfc: { name: "HDFC Bank", hq: "Mumbai", color: "#004C8F", sector: "Banking" },
  icici: { name: "ICICI Bank", hq: "Mumbai", color: "#B02A30", sector: "Banking" },
  reliance: { name: "Reliance Industries", hq: "Mumbai / Jamnagar", color: "#0E4C92", sector: "Conglomerate" },
  tatamotors: { name: "Tata Motors", hq: "Pune / Jamshedpur", color: "#1C3F94", sector: "Automobile" },
  maruti: { name: "Maruti Suzuki", hq: "Gurugram / Manesar", color: "#2B3990", sector: "Automobile" },
  mahindra: { name: "Mahindra & Mahindra", hq: "Mumbai / Chennai", color: "#C8102E", sector: "Automobile" },
  lnt: { name: "Larsen & Toubro", hq: "Mumbai / Chennai", color: "#F7A600", sector: "Engineering & Construction" },
  siemens: { name: "Siemens", hq: "Mumbai / Bengaluru", color: "#009999", sector: "Engineering" },
  bosch: { name: "Bosch", hq: "Bengaluru", color: "#E20015", sector: "Engineering" },
  abb: { name: "ABB", hq: "Bengaluru / Vadodara", color: "#FF000F", sector: "Electrical" },
  hul: { name: "Hindustan Unilever", hq: "Mumbai", color: "#1F36C7", sector: "FMCG" },
  pg: { name: "Procter & Gamble", hq: "Mumbai", color: "#003DA5", sector: "FMCG" },
  nestle: { name: "Nestlé India", hq: "Gurugram", color: "#63513D", sector: "FMCG" },
  itc: { name: "ITC Limited", hq: "Kolkata / Bengaluru", color: "#173A64", sector: "FMCG & Hotels" },
  apollo: { name: "Apollo Hospitals", hq: "Chennai / Hyderabad", color: "#00599C", sector: "Healthcare" },
  sunpharma: { name: "Sun Pharma", hq: "Mumbai / Vadodara", color: "#F58220", sector: "Pharmaceuticals" },
  cipla: { name: "Cipla", hq: "Mumbai / Goa", color: "#0066B3", sector: "Pharmaceuticals" },
  flipkart: { name: "Flipkart", hq: "Bengaluru", color: "#2874F0", sector: "E-commerce" },
  byjus: { name: "EdTech Learning Co.", hq: "Bengaluru", color: "#813588", sector: "Education" },
  taj: { name: "IHCL (Taj Hotels)", hq: "Mumbai", color: "#A67C2E", sector: "Hospitality" },
  azb: { name: "Top-tier Law Firm", hq: "Mumbai / Delhi", color: "#333F48", sector: "Legal" },
};

// ------------------------------------------------------ PRIVATE JOB ROLES ---
// level: 0 Intern/Trainee · 1 Entry · 2 Mid · 3 Senior · 4 Lead/Manager · 5 Director/GM · 6 MD/CEO/CXO
const LEVELS = ["Intern / Trainee", "Entry Level", "Mid Level", "Senior", "Lead / Manager", "Director / GM", "MD / CEO / CXO"];

const ROLES = [
  // ---- Software & IT
  { t: "Software Engineer Intern", lv: 0, x: 0, d: DG.CS, s: ["python", "java", "data structures", "git", "sql"], sal: [3, 6], c: ["google", "microsoft", "amazon", "adobe"], dept: "Software" },
  { t: "Associate Software Engineer", lv: 1, x: 0, d: DG.CS, s: ["java", "python", "sql", "data structures", "git", "rest api"], sal: [3.5, 8], c: ["tcs", "infosys", "wipro", "accenture", "cognizant", "hcl", "capgemini", "techm"], dept: "Software" },
  { t: "Software Development Engineer (SDE-1)", lv: 1, x: 0, d: DG.CS, s: ["data structures", "java", "c++", "system design", "sql", "git"], sal: [15, 30], c: ["amazon", "microsoft", "google", "flipkart", "oracle"], dept: "Software" },
  { t: "Frontend Developer", lv: 1, x: 0, d: DG.CS, s: ["javascript", "react", "html", "css", "typescript", "git"], sal: [4, 12], c: ["infosys", "accenture", "flipkart", "adobe"], dept: "Software" },
  { t: "Backend Developer", lv: 1, x: 1, d: DG.CS, s: ["node.js", "python", "rest api", "sql", "mongodb", "docker"], sal: [5, 14], c: ["tcs", "ibm", "oracle", "flipkart"], dept: "Software" },
  { t: "Full Stack Developer", lv: 2, x: 2, d: DG.CS, s: ["javascript", "react", "node.js", "mongodb", "sql", "rest api", "git"], sal: [6, 18], c: ["wipro", "capgemini", "techm", "accenture", "sap"], dept: "Software" },
  { t: "Java Developer", lv: 2, x: 2, d: DG.CS, s: ["java", "spring boot", "sql", "rest api", "system design", "git"], sal: [6, 16], c: ["tcs", "hcl", "cognizant", "jpm", "gs"], dept: "Software" },
  { t: "Mobile App Developer", lv: 2, x: 1, d: DG.CS, s: ["android", "kotlin", "flutter", "rest api", "git"], sal: [5, 15], c: ["flipkart", "techm", "infosys"], dept: "Software" },
  { t: "QA / Test Engineer", lv: 1, x: 0, d: DG.CS, s: ["manual testing", "automation testing", "selenium", "api testing", "jira", "sql"], sal: [3.5, 9], c: ["tcs", "infosys", "cognizant", "capgemini"], dept: "Software" },
  { t: "DevOps Engineer", lv: 2, x: 2, d: DG.CS, s: ["aws", "docker", "kubernetes", "ci/cd", "linux", "terraform", "git"], sal: [8, 22], c: ["ibm", "accenture", "microsoft", "amazon", "oracle"], dept: "Cloud & DevOps" },
  { t: "Cloud Engineer", lv: 2, x: 2, d: DG.CS, s: ["aws", "azure", "linux", "networking", "docker", "terraform"], sal: [7, 20], c: ["microsoft", "amazon", "google", "hcl"], dept: "Cloud & DevOps" },
  { t: "Cybersecurity Analyst", lv: 1, x: 1, d: DG.CS, s: ["network security", "siem", "vulnerability assessment", "linux", "networking", "ethical hacking"], sal: [5, 14], c: ["cisco", "deloitte", "kpmg", "ibm", "pwc"], dept: "Security" },
  { t: "Senior Software Engineer", lv: 3, x: 5, d: DG.CS, s: ["system design", "java", "python", "aws", "docker", "data structures", "leadership"], sal: [20, 45], c: ["google", "microsoft", "amazon", "adobe", "sap", "gs"], dept: "Software" },
  { t: "Tech Lead", lv: 4, x: 7, d: DG.CS, s: ["system design", "leadership", "agile", "aws", "stakeholder management", "java"], sal: [28, 55], c: ["infosys", "accenture", "ibm", "oracle", "flipkart"], dept: "Software" },
  { t: "Solutions / Cloud Architect", lv: 4, x: 9, d: DG.CS, s: ["aws", "azure", "system design", "kubernetes", "terraform", "stakeholder management"], sal: [35, 70], c: ["microsoft", "amazon", "accenture", "capgemini"], dept: "Cloud & DevOps" },
  { t: "Engineering Manager", lv: 4, x: 10, d: DG.CS, s: ["team management", "leadership", "system design", "agile", "stakeholder management", "project management"], sal: [45, 90], c: ["google", "microsoft", "amazon", "flipkart", "adobe"], dept: "Software" },
  { t: "Director of Engineering", lv: 5, x: 14, d: DG.CS, s: ["leadership", "strategic planning", "team management", "budgeting", "system design", "stakeholder management"], sal: [80, 150], c: ["microsoft", "oracle", "sap", "flipkart"], dept: "Leadership" },
  { t: "Chief Technology Officer (CTO)", lv: 6, x: 18, d: DG.CS, s: ["business strategy", "leadership", "strategic planning", "board management", "system design", "budgeting"], sal: [150, 400], c: ["flipkart", "reliance", "techm"], dept: "C-Suite" },
  // ---- Data & AI
  { t: "Data Analyst", lv: 1, x: 0, d: DG.DATA.concat(["bcom", "bba", "mba"]), s: ["sql", "excel", "power bi", "tableau", "python", "statistics"], sal: [4, 10], c: ["deloitte", "ey", "accenture", "hul", "flipkart", "icici"], dept: "Data & AI" },
  { t: "Business Intelligence Developer", lv: 2, x: 2, d: DG.DATA, s: ["sql", "power bi", "tableau", "data analysis", "excel"], sal: [6, 15], c: ["kpmg", "capgemini", "hdfc"], dept: "Data & AI" },
  { t: "Data Scientist", lv: 2, x: 2, d: DG.DATA, s: ["python", "machine learning", "statistics", "sql", "pandas", "scikit-learn", "deep learning"], sal: [10, 28], c: ["amazon", "google", "flipkart", "jpm", "reliance", "ibm"], dept: "Data & AI" },
  { t: "Machine Learning Engineer", lv: 2, x: 2, d: DG.DATA, s: ["python", "machine learning", "deep learning", "pytorch", "tensorflow", "docker", "aws"], sal: [12, 32], c: ["microsoft", "google", "qualcomm", "intel", "adobe"], dept: "Data & AI" },
  { t: "NLP / Generative AI Engineer", lv: 2, x: 1, d: DG.DATA, s: ["python", "nlp", "generative ai", "deep learning", "pytorch", "fastapi"], sal: [12, 35], c: ["microsoft", "google", "accenture", "infosys", "tcs"], dept: "Data & AI" },
  { t: "Data Engineer", lv: 2, x: 2, d: DG.DATA, s: ["python", "sql", "big data", "aws", "pandas", "ci/cd"], sal: [9, 24], c: ["amazon", "flipkart", "deloitte", "ibm"], dept: "Data & AI" },
  { t: "Senior Data Scientist", lv: 3, x: 5, d: DG.DATA, s: ["machine learning", "deep learning", "python", "statistics", "stakeholder management", "nlp"], sal: [25, 50], c: ["amazon", "gs", "jpm", "microsoft"], dept: "Data & AI" },
  { t: "Head of AI / Analytics", lv: 5, x: 12, d: DG.DATA, s: ["machine learning", "leadership", "business strategy", "team management", "generative ai", "stakeholder management"], sal: [70, 140], c: ["reliance", "hdfc", "accenture"], dept: "Leadership" },
  // ---- Design
  { t: "UI/UX Designer", lv: 1, x: 0, d: DG.DESIGN, s: ["figma", "ui design", "ux research", "wireframing", "adobe xd"], sal: [4, 12], c: ["adobe", "flipkart", "infosys", "accenture"], dept: "Design" },
  { t: "Product Designer", lv: 3, x: 4, d: DG.DESIGN, s: ["figma", "ui design", "ux research", "wireframing", "stakeholder management"], sal: [15, 35], c: ["microsoft", "google", "adobe"], dept: "Design" },
  { t: "Graphic Designer", lv: 1, x: 0, d: ["bdes", "ba", "bjmc", "bca"], s: ["photoshop", "illustrator", "branding", "figma"], sal: [3, 7], c: ["hul", "itc", "byjus"], dept: "Design" },
  // ---- Product & Business
  { t: "Business Analyst", lv: 1, x: 1, d: ["mba", "bba", "btech_cse", "btech_it", "bcom", "bca"], s: ["sql", "excel", "data analysis", "stakeholder management", "jira", "communication"], sal: [5, 14], c: ["accenture", "deloitte", "cognizant", "jpm", "kpmg"], dept: "Business" },
  { t: "Management Trainee", lv: 0, x: 0, d: DG.MGMT.concat(["bcom", "btech_mech", "btech_cse"]), s: ["communication", "excel", "problem solving", "teamwork", "presentation"], sal: [6, 14], c: ["hul", "pg", "itc", "nestle", "tatamotors", "mahindra", "reliance"], dept: "Business" },
  { t: "Product Manager", lv: 3, x: 4, d: ["mba", "btech_cse", "btech_it", "bba"], s: ["product management", "stakeholder management", "data analysis", "agile", "market research", "communication"], sal: [20, 45], c: ["microsoft", "flipkart", "amazon", "adobe", "google"], dept: "Product" },
  { t: "Project Manager", lv: 4, x: 7, d: ["mba", "btech_cse", "btech_civil", "btech_mech", "bba"], s: ["project management", "agile", "stakeholder management", "budgeting", "team management", "jira"], sal: [20, 40], c: ["tcs", "infosys", "lnt", "ibm", "capgemini"], dept: "Management" },
  { t: "Management Consultant", lv: 2, x: 2, d: ["mba", "ca", "btech_cse", "btech_mech", "bcom"], s: ["business strategy", "excel", "presentation", "stakeholder management", "problem solving", "market research"], sal: [14, 30], c: ["deloitte", "pwc", "ey", "kpmg", "accenture"], dept: "Consulting" },
  { t: "Operations Manager", lv: 4, x: 8, d: ["mba", "btech_mech", "bba", "bcom"], s: ["operations management", "supply chain", "team management", "lean six sigma", "budgeting"], sal: [18, 35], c: ["amazon", "flipkart", "reliance", "nestle"], dept: "Operations" },
  { t: "Supply Chain Analyst", lv: 1, x: 0, d: ["mba", "btech_mech", "bba", "bcom"], s: ["supply chain", "excel", "sap", "data analysis"], sal: [4, 10], c: ["amazon", "hul", "pg", "maruti"], dept: "Operations" },
  { t: "General Manager", lv: 5, x: 12, d: ["mba", "btech_mech", "ca", "btech_cse"], s: ["p&l management", "leadership", "strategic planning", "operations management", "team management", "budgeting"], sal: [50, 100], c: ["tatamotors", "itc", "reliance", "lnt", "taj"], dept: "Leadership" },
  { t: "Vice President – Strategy", lv: 5, x: 14, d: ["mba", "ca"], s: ["business strategy", "strategic planning", "mergers & acquisitions", "stakeholder management", "leadership"], sal: [70, 150], c: ["reliance", "mahindra", "gs", "hdfc"], dept: "Leadership" },
  { t: "Managing Director (MD)", lv: 6, x: 18, d: ["mba", "ca", "btech_mech", "btech_cse"], s: ["leadership", "business strategy", "p&l management", "board management", "stakeholder management", "strategic planning"], sal: [200, 600], c: ["siemens", "bosch", "abb", "nestle", "pg"], dept: "C-Suite" },
  { t: "Chief Executive Officer (CEO)", lv: 6, x: 20, d: ["mba", "ca", "btech_cse", "btech_mech"], s: ["leadership", "business strategy", "board management", "fundraising", "p&l management", "change management"], sal: [300, 1000], c: ["techm", "hul", "itc"], dept: "C-Suite" },
  { t: "Chief Operating Officer (COO)", lv: 6, x: 18, d: ["mba", "btech_mech", "bba"], s: ["operations management", "leadership", "p&l management", "supply chain", "strategic planning"], sal: [150, 400], c: ["flipkart", "maruti", "apollo"], dept: "C-Suite" },
  // ---- Finance & Banking
  { t: "Accountant", lv: 1, x: 0, d: DG.COMM, s: ["accounting", "tally", "gst", "excel", "taxation"], sal: [2.5, 6], c: ["itc", "reliance", "apollo", "taj"], dept: "Finance" },
  { t: "Audit Associate", lv: 1, x: 0, d: ["ca", "bcom", "mcom", "cma"], s: ["auditing", "accounting", "ifrs", "excel", "taxation"], sal: [5, 12], c: ["deloitte", "pwc", "ey", "kpmg"], dept: "Finance" },
  { t: "Chartered Accountant", lv: 2, x: 0, d: ["ca"], s: ["auditing", "taxation", "ifrs", "accounting", "financial analysis", "gst"], sal: [9, 20], c: ["deloitte", "kpmg", "reliance", "hul", "tatamotors"], dept: "Finance" },
  { t: "Financial Analyst", lv: 1, x: 1, d: DG.FIN.concat(["bsc", "btech_cse"]), s: ["financial analysis", "financial modeling", "excel", "budgeting", "power bi"], sal: [5, 14], c: ["gs", "jpm", "hdfc", "icici", "pg"], dept: "Finance" },
  { t: "Investment Banking Analyst", lv: 1, x: 0, d: ["mba", "ca", "bcom", "btech_cse"], s: ["financial modeling", "excel", "mergers & acquisitions", "presentation", "financial analysis"], sal: [14, 30], c: ["gs", "jpm"], dept: "Finance" },
  { t: "Relationship Manager (Banking)", lv: 2, x: 2, d: ["mba", "bcom", "bba", "ba"], s: ["banking", "sales", "customer service", "crm", "communication", "negotiation"], sal: [5, 12], c: ["hdfc", "icici", "jpm"], dept: "Banking" },
  { t: "Finance Manager", lv: 4, x: 8, d: DG.FIN, s: ["budgeting", "financial analysis", "taxation", "ifrs", "team management", "sap"], sal: [20, 40], c: ["hul", "siemens", "nestle", "maruti"], dept: "Finance" },
  { t: "Chief Financial Officer (CFO)", lv: 6, x: 18, d: ["ca", "mba", "cma"], s: ["financial analysis", "board management", "fundraising", "mergers & acquisitions", "leadership", "taxation"], sal: [150, 500], c: ["reliance", "tatamotors", "apollo"], dept: "C-Suite" },
  // ---- Marketing, Sales, HR
  { t: "Digital Marketing Executive", lv: 1, x: 0, d: ["bba", "mba", "bjmc", "ba", "bcom"], s: ["seo", "sem", "social media marketing", "google analytics", "content marketing"], sal: [3, 7], c: ["byjus", "flipkart", "nestle", "hul"], dept: "Marketing" },
  { t: "Brand Manager", lv: 3, x: 4, d: ["mba"], s: ["branding", "market research", "digital marketing", "budgeting", "stakeholder management"], sal: [18, 35], c: ["hul", "pg", "itc", "nestle"], dept: "Marketing" },
  { t: "Marketing Manager", lv: 4, x: 7, d: ["mba", "bba", "bjmc"], s: ["digital marketing", "branding", "team management", "budgeting", "market research", "google analytics"], sal: [20, 40], c: ["flipkart", "maruti", "mahindra", "sunpharma"], dept: "Marketing" },
  { t: "Sales Executive", lv: 1, x: 0, d: ["bba", "bcom", "ba", "mba", "btech_mech", "bpharm"], s: ["sales", "communication", "negotiation", "crm", "customer service"], sal: [3, 6], c: ["hdfc", "icici", "maruti", "sunpharma", "cipla"], dept: "Sales" },
  { t: "Area Sales Manager", lv: 3, x: 5, d: ["mba", "bba", "bcom", "bpharm"], s: ["sales", "team management", "negotiation", "crm", "market research"], sal: [10, 20], c: ["hul", "itc", "cipla", "tatamotors"], dept: "Sales" },
  { t: "HR Executive", lv: 1, x: 0, d: ["mba", "bba", "ba", "ma"], s: ["recruitment", "employee relations", "payroll", "communication", "excel"], sal: [3, 7], c: ["tcs", "infosys", "wipro", "apollo", "taj"], dept: "Human Resources" },
  { t: "Talent Acquisition Specialist", lv: 2, x: 2, d: ["mba", "bba", "ba"], s: ["recruitment", "stakeholder management", "communication", "hr analytics", "negotiation"], sal: [6, 14], c: ["amazon", "accenture", "capgemini"], dept: "Human Resources" },
  { t: "HR Manager", lv: 4, x: 8, d: ["mba", "ma"], s: ["performance management", "employee relations", "labour law", "team management", "hr analytics", "recruitment"], sal: [18, 35], c: ["siemens", "lnt", "hul", "reliance"], dept: "Human Resources" },
  { t: "Customer Support Associate", lv: 0, x: 0, d: ["ba", "bcom", "bsc", "bba", "12th_com", "12th_arts", "12th_sci"], s: ["customer service", "communication", "english", "crm"], sal: [2.2, 4.5], c: ["amazon", "flipkart", "techm", "wipro"], dept: "Support" },
  // ---- Core engineering
  { t: "Graduate Engineer Trainee (Mechanical)", lv: 0, x: 0, d: DG.MECH, s: ["autocad", "solidworks", "manufacturing", "quality control"], sal: [4, 8], c: ["tatamotors", "maruti", "mahindra", "lnt", "bosch"], dept: "Core Engineering" },
  { t: "Design Engineer (CAD)", lv: 2, x: 2, d: DG.MECH, s: ["solidworks", "catia", "autocad", "ansys"], sal: [5, 12], c: ["bosch", "mahindra", "tatamotors", "siemens"], dept: "Core Engineering" },
  { t: "Production / Quality Engineer", lv: 1, x: 1, d: DG.MECH.concat(["btech_chem"]), s: ["manufacturing", "quality control", "lean six sigma", "autocad"], sal: [3.5, 8], c: ["maruti", "tatamotors", "hul", "reliance"], dept: "Core Engineering" },
  { t: "Civil Site Engineer", lv: 1, x: 0, d: DG.CIVIL, s: ["autocad", "site supervision", "estimation", "surveying", "staad pro"], sal: [3, 7], c: ["lnt", "reliance"], dept: "Core Engineering" },
  { t: "Structural Engineer", lv: 2, x: 3, d: ["btech_civil", "mtech"], s: ["staad pro", "autocad", "revit", "estimation"], sal: [6, 14], c: ["lnt"], dept: "Core Engineering" },
  { t: "Electrical Engineer", lv: 1, x: 0, d: DG.ELEC, s: ["power systems", "plc", "autocad", "circuit design"], sal: [3.5, 8], c: ["siemens", "abb", "lnt", "reliance"], dept: "Core Engineering" },
  { t: "Embedded Systems Engineer", lv: 2, x: 1, d: DG.ECE.concat(["btech_cse"]), s: ["embedded c", "microcontrollers", "c", "iot", "pcb design"], sal: [5, 14], c: ["bosch", "intel", "qualcomm", "tatamotors"], dept: "Core Engineering" },
  { t: "VLSI Design Engineer", lv: 2, x: 1, d: DG.ECE, s: ["vlsi", "circuit design", "c", "matlab"], sal: [8, 22], c: ["intel", "qualcomm"], dept: "Core Engineering" },
  { t: "Chemical Process Engineer", lv: 1, x: 0, d: ["btech_chem", "mtech"], s: ["manufacturing", "quality control", "chemistry lab", "lean six sigma"], sal: [4, 9], c: ["reliance", "hul", "sunpharma"], dept: "Core Engineering" },
  { t: "Plant Manager", lv: 5, x: 12, d: DG.MECH.concat(["btech_chem", "btech_eee", "mba"]), s: ["operations management", "manufacturing", "lean six sigma", "team management", "p&l management"], sal: [40, 80], c: ["maruti", "tatamotors", "hul", "nestle"], dept: "Leadership" },
  { t: "Architect", lv: 1, x: 0, d: ["barch"], s: ["architecture design", "autocad", "revit"], sal: [4, 9], c: ["lnt"], dept: "Architecture" },
  // ---- Healthcare & Pharma
  { t: "Medical Officer / Resident Doctor", lv: 1, x: 0, d: ["mbbs", "md"], s: ["diagnosis", "patient care", "emergency care"], sal: [8, 15], c: ["apollo"], dept: "Healthcare" },
  { t: "Consultant Physician", lv: 3, x: 5, d: ["md"], s: ["diagnosis", "patient care", "emergency care", "research"], sal: [25, 60], c: ["apollo"], dept: "Healthcare" },
  { t: "Dental Surgeon", lv: 1, x: 0, d: ["bds"], s: ["patient care", "diagnosis"], sal: [4, 9], c: ["apollo"], dept: "Healthcare" },
  { t: "Staff Nurse", lv: 1, x: 0, d: ["bsc_nursing"], s: ["patient care", "emergency care", "communication"], sal: [3, 6], c: ["apollo"], dept: "Healthcare" },
  { t: "Physiotherapist", lv: 1, x: 0, d: ["bpt"], s: ["patient care", "communication"], sal: [3, 6], c: ["apollo"], dept: "Healthcare" },
  { t: "Pharmacist", lv: 1, x: 0, d: ["bpharm", "dpharm"], s: ["pharmacology", "customer service"], sal: [2.5, 5], c: ["apollo", "sunpharma", "cipla"], dept: "Pharma" },
  { t: "Clinical Research Associate", lv: 1, x: 0, d: ["bpharm", "msc", "bsc", "mbbs"], s: ["clinical research", "pharmacology", "compliance", "communication"], sal: [4, 9], c: ["sunpharma", "cipla", "ibm"], dept: "Pharma" },
  { t: "Medical Representative", lv: 1, x: 0, d: ["bpharm", "bsc", "dpharm"], s: ["sales", "pharmacology", "communication", "negotiation"], sal: [3, 6], c: ["sunpharma", "cipla"], dept: "Pharma" },
  // ---- Legal, education, media, hospitality
  { t: "Legal Associate", lv: 1, x: 0, d: ["llb", "llm"], s: ["legal research", "drafting", "contract law", "corporate law"], sal: [6, 15], c: ["azb", "deloitte", "ey"], dept: "Legal" },
  { t: "Corporate Counsel", lv: 3, x: 5, d: ["llb", "llm", "cs"], s: ["contract law", "compliance", "corporate law", "drafting", "stakeholder management"], sal: [20, 45], c: ["reliance", "hul", "microsoft"], dept: "Legal" },
  { t: "Company Secretary", lv: 2, x: 0, d: ["cs"], s: ["compliance", "corporate law", "board management", "drafting"], sal: [6, 14], c: ["itc", "mahindra", "hdfc"], dept: "Legal" },
  { t: "Teacher / Academic Counsellor", lv: 1, x: 0, d: ["bed", "ba", "bsc", "ma", "msc"], s: ["lesson planning", "classroom management", "communication", "curriculum development"], sal: [3, 7], c: ["byjus"], dept: "Education" },
  { t: "Content Writer", lv: 1, x: 0, d: ["ba", "bjmc", "ma"], s: ["content writing", "seo", "editing", "english"], sal: [3, 6], c: ["byjus", "flipkart", "infosys"], dept: "Media & Content" },
  { t: "Hotel Operations Trainee", lv: 0, x: 0, d: ["bhm"], s: ["hospitality", "customer service", "communication", "teamwork"], sal: [2.5, 5], c: ["taj", "itc"], dept: "Hospitality" },
  { t: "Agri Business Officer", lv: 1, x: 0, d: ["bsc_agri", "mba"], s: ["agronomy", "sales", "market research", "communication"], sal: [3.5, 7], c: ["itc", "mahindra", "icici"], dept: "Agriculture" },
];

// expand roles × companies into openings
const CITIES = ["Bengaluru", "Hyderabad", "Chennai", "Pune", "Mumbai", "Gurugram", "Noida", "Kolkata", "Remote / Hybrid"];
const PRIVATE_JOBS = [];
ROLES.forEach((r, ri) => {
  r.c.filter(Boolean).forEach((cid, ci) => {
    const co = COMPANIES[cid]; if (!co) return;
    PRIVATE_JOBS.push({
      id: `p${ri}_${ci}`, title: r.t, company: cid, level: r.lv, minExp: r.x,
      degrees: r.d, skills: r.s, salary: r.sal, dept: r.dept,
      location: co.hq.split(" / ")[ci % co.hq.split(" / ").length] || CITIES[(ri + ci) % CITIES.length],
      type: r.lv === 0 && /Intern/.test(r.t) ? "Internship" : "Full-time",
      posted: 1 + ((ri * 7 + ci * 3) % 28),
      openings: 1 + ((ri + ci * 5) % 12),
    });
  });
});

// ------------------------------------------------------- GOVERNMENT JOBS ----
// qual.min = min education level; qual.any = acceptable degree ids (any of);
// age [min, max]; relax: OBC +3, SC/ST +5, PwD +10 (general rule-of-thumb)
const GOVT_JOBS = [
  { id: "g1", name: "Civil Services Examination (IAS / IPS / IFS)", org: "UPSC", posts: ["IAS Officer", "IPS Officer", "IFS (Foreign Service)", "IRS Officer"], qual: { min: 3, text: "Any graduate" }, age: [21, 32], skills: ["general awareness", "current affairs", "english", "problem solving", "communication"], pay: "Level 10 (₹56,100+)", sector: "Central Civil Services", vac: 1056 },
  { id: "g2", name: "Engineering Services Examination (IES)", org: "UPSC", posts: ["Assistant Executive Engineer", "Indian Railway Service of Engineers", "Central Engineering Service"], qual: { min: 3, any: ["btech_mech", "btech_civil", "btech_eee", "btech_ece", "mtech"], text: "B.E./B.Tech (Civil, Mech, Electrical, E&T)" }, age: [21, 30], skills: ["quantitative aptitude", "reasoning", "power systems", "manufacturing", "site supervision", "circuit design"], pay: "Level 10 (₹56,100+)", sector: "Engineering", vac: 167 },
  { id: "g3", name: "Combined Defence Services (CDS)", org: "UPSC", posts: ["Indian Military Academy (Officer)", "Air Force Academy", "Naval Academy", "OTA (SSC)"], qual: { min: 3, text: "Graduate (B.Tech for Navy/AF)" }, age: [20, 24], noRelax: true, skills: ["english", "general awareness", "quantitative aptitude", "physical fitness", "leadership"], pay: "Lieutenant (₹56,100+)", sector: "Defence", vac: 457 },
  { id: "g4", name: "CAPF Assistant Commandant", org: "UPSC", posts: ["Assistant Commandant – BSF / CRPF / CISF / ITBP / SSB"], qual: { min: 3, text: "Any graduate" }, age: [20, 25], skills: ["general awareness", "physical fitness", "leadership", "english"], pay: "Level 10", sector: "Defence / Police", vac: 506 },
  { id: "g5", name: "Combined Medical Services (CMS)", org: "UPSC", posts: ["Assistant Divisional Medical Officer (Railways)", "General Duty Medical Officer", "Junior Scale (CHS)"], qual: { min: 3, any: ["mbbs", "md"], text: "MBBS" }, age: [21, 32], skills: ["diagnosis", "patient care", "emergency care"], pay: "Level 10", sector: "Health", vac: 827 },
  { id: "g6", name: "Indian Forest Service (IFoS)", org: "UPSC", posts: ["Indian Forest Service Officer"], qual: { min: 3, any: ["bsc", "bsc_agri", "btech_civil", "btech_mech", "btech_chem", "btech_eee", "msc"], text: "Graduate in Science / Agriculture / Engineering" }, age: [21, 32], skills: ["agronomy", "general awareness", "statistics", "research"], pay: "Level 10", sector: "Environment", vac: 150 },
  { id: "g7", name: "Combined Graduate Level (SSC CGL)", org: "SSC", posts: ["Income Tax Inspector", "Assistant Section Officer", "Central Excise / GST Inspector", "Auditor", "Junior Statistical Officer", "Sub-Inspector (CBI)"], qual: { min: 3, text: "Any graduate" }, age: [18, 32], skills: ["quantitative aptitude", "reasoning", "english", "general awareness", "excel"], pay: "Level 4–7 (₹25,500–₹1,42,400)", sector: "Central Govt", vac: 17727 },
  { id: "g8", name: "Combined Higher Secondary Level (SSC CHSL)", org: "SSC", posts: ["Lower Division Clerk", "Junior Secretariat Assistant", "Data Entry Operator", "Postal Assistant"], qual: { min: 2, text: "12th pass" }, age: [18, 27], skills: ["quantitative aptitude", "reasoning", "english", "general awareness", "excel"], pay: "Level 2–4", sector: "Central Govt", vac: 3712 },
  { id: "g9", name: "SSC Multi-Tasking Staff (MTS) & Havaldar", org: "SSC", posts: ["Multi-Tasking Staff", "Havaldar (CBIC & CBN)"], qual: { min: 1, text: "10th pass" }, age: [18, 25], skills: ["reasoning", "quantitative aptitude", "general awareness", "english"], pay: "Level 1", sector: "Central Govt", vac: 8326 },
  { id: "g10", name: "SSC Junior Engineer (JE)", org: "SSC", posts: ["Junior Engineer (Civil)", "Junior Engineer (Mechanical)", "Junior Engineer (Electrical)"], qual: { min: 2.5, any: ["diploma_eng", "btech_civil", "btech_mech", "btech_eee", "mtech"], text: "Diploma / B.E. in Civil, Mech or Electrical" }, age: [18, 32], skills: ["site supervision", "estimation", "power systems", "manufacturing", "autocad"], pay: "Level 6 (₹35,400+)", sector: "Engineering", vac: 968 },
  { id: "g11", name: "SSC GD Constable", org: "SSC", posts: ["Constable (GD) – BSF / CISF / CRPF / ITBP / SSB / Assam Rifles"], qual: { min: 1, text: "10th pass" }, age: [18, 23], skills: ["physical fitness", "general awareness", "reasoning"], pay: "Level 3", sector: "Defence / Police", vac: 39481 },
  { id: "g12", name: "IBPS Probationary Officer (PO)", org: "IBPS", posts: ["Probationary Officer / Management Trainee in Public Sector Banks"], qual: { min: 3, text: "Any graduate" }, age: [20, 30], skills: ["quantitative aptitude", "reasoning", "english", "banking", "general awareness"], pay: "₹48,480+ basic", sector: "Banking", vac: 4455 },
  { id: "g13", name: "IBPS Clerk", org: "IBPS", posts: ["Clerk / Customer Service Associate"], qual: { min: 3, text: "Any graduate" }, age: [20, 28], skills: ["quantitative aptitude", "reasoning", "english", "excel", "customer service"], pay: "₹24,050+ basic", sector: "Banking", vac: 6128 },
  { id: "g14", name: "IBPS Specialist Officer – IT Officer", org: "IBPS", posts: ["IT Officer (Scale I)"], qual: { min: 3, any: ["btech_cse", "btech_it", "btech_ece", "btech_aids", "mca", "bca", "bsc_cs", "mtech"], text: "B.E./B.Tech (CS/IT/ECE) or MCA" }, age: [20, 30], skills: ["networking", "dbms", "data structures", "network security", "sql", "linux"], pay: "₹48,480+ basic", sector: "Banking", vac: 170 },
  { id: "g15", name: "SBI Probationary Officer", org: "SBI", posts: ["Probationary Officer"], qual: { min: 3, text: "Any graduate" }, age: [21, 30], skills: ["quantitative aptitude", "reasoning", "english", "banking", "general awareness"], pay: "₹48,480+ basic", sector: "Banking", vac: 2000 },
  { id: "g16", name: "RBI Grade B Officer", org: "Reserve Bank of India", posts: ["Officer Grade B (DR) – General / DEPR / DSIM"], qual: { min: 3, text: "Graduate (60%) / PG (55%)" }, age: [21, 30], skills: ["financial analysis", "general awareness", "statistics", "english", "banking"], pay: "₹55,200+ basic", sector: "Banking / Regulator", vac: 94 },
  { id: "g17", name: "RBI Assistant", org: "Reserve Bank of India", posts: ["Assistant"], qual: { min: 3, text: "Any graduate (50%)" }, age: [20, 28], skills: ["quantitative aptitude", "reasoning", "english", "excel"], pay: "₹20,700+ basic", sector: "Banking / Regulator", vac: 450 },
  { id: "g18", name: "NABARD Grade A (Assistant Manager)", org: "NABARD", posts: ["Assistant Manager – Rural Development Banking Service"], qual: { min: 3, text: "Graduate (60%) / PG / CA / MBA" }, age: [21, 30], skills: ["agronomy", "banking", "general awareness", "financial analysis"], pay: "₹44,500+ basic", sector: "Banking / Rural", vac: 102 },
  { id: "g19", name: "SEBI Grade A (Assistant Manager)", org: "SEBI", posts: ["Assistant Manager – General / Legal / IT / Research"], qual: { min: 4, any: ["ca", "cma", "cs", "llb", "mba", "btech_cse", "btech_it", "mcom", "ma", "msc"], text: "PG / CA / CS / CMA / LLB / B.E." }, age: [21, 30], skills: ["financial analysis", "compliance", "corporate law", "statistics", "english"], pay: "₹44,500+ basic", sector: "Regulator", vac: 97 },
  { id: "g20", name: "LIC Assistant Administrative Officer (AAO)", org: "LIC", posts: ["AAO (Generalist)", "AAO (IT / CA / Actuarial)"], qual: { min: 3, text: "Any graduate" }, age: [21, 30], skills: ["quantitative aptitude", "reasoning", "english", "general awareness", "financial analysis"], pay: "₹53,600+ basic", sector: "Insurance", vac: 300 },
  { id: "g21", name: "RRB NTPC (Graduate Level)", org: "Railway Recruitment Board", posts: ["Station Master", "Goods Train Manager", "Senior Clerk cum Typist", "Chief Commercial cum Ticket Supervisor"], qual: { min: 3, text: "Any graduate" }, age: [18, 33], skills: ["quantitative aptitude", "reasoning", "general awareness"], pay: "Level 5–6", sector: "Railways", vac: 8113 },
  { id: "g22", name: "RRB Group D", org: "Railway Recruitment Board", posts: ["Track Maintainer", "Assistant (Workshop)", "Helper / Assistant", "Pointsman"], qual: { min: 1, text: "10th pass / ITI" }, age: [18, 33], skills: ["physical fitness", "reasoning", "general awareness"], pay: "Level 1 (₹18,000+)", sector: "Railways", vac: 32438 },
  { id: "g23", name: "RRB Assistant Loco Pilot (ALP)", org: "Railway Recruitment Board", posts: ["Assistant Loco Pilot", "Technician"], qual: { min: 2, any: ["iti", "diploma_eng", "btech_mech", "btech_eee", "btech_ece"], text: "10th + ITI or Diploma / B.E. (Mech/Elec)" }, age: [18, 30], skills: ["manufacturing", "power systems", "reasoning", "quantitative aptitude"], pay: "Level 2 (₹19,900+)", sector: "Railways", vac: 18799 },
  { id: "g24", name: "RRB Junior Engineer (JE)", org: "Railway Recruitment Board", posts: ["Junior Engineer", "Depot Material Superintendent", "Chemical & Metallurgical Assistant"], qual: { min: 2.5, any: ["diploma_eng", "btech_civil", "btech_mech", "btech_eee", "btech_ece", "btech_cse", "btech_chem"], text: "Diploma / B.E. in relevant engineering" }, age: [18, 33], skills: ["site supervision", "manufacturing", "power systems", "circuit design", "autocad"], pay: "Level 6 (₹35,400+)", sector: "Railways", vac: 7951 },
  { id: "g25", name: "ISRO Scientist / Engineer 'SC'", org: "ISRO", posts: ["Scientist/Engineer SC – Electronics", "Scientist/Engineer SC – Mechanical", "Scientist/Engineer SC – Computer Science"], qual: { min: 3, any: ["btech_ece", "btech_mech", "btech_cse", "btech_it", "btech_aero", "btech_eee", "mtech"], text: "B.E./B.Tech (65%) in ECE / Mech / CS" }, age: [18, 28], skills: ["circuit design", "c++", "data structures", "ansys", "matlab", "embedded c"], pay: "Level 10 (₹56,100+)", sector: "Space Research", vac: 63 },
  { id: "g26", name: "DRDO Scientist 'B'", org: "DRDO (RAC)", posts: ["Scientist B – Electronics / Mechanical / Computer Science / Physics"], qual: { min: 3, any: ["btech_ece", "btech_mech", "btech_cse", "btech_aero", "btech_eee", "mtech", "msc", "phd"], text: "B.E./B.Tech or M.Sc with valid GATE score" }, age: [21, 35], skills: ["research", "circuit design", "machine learning", "matlab", "embedded c", "data structures"], pay: "Level 10", sector: "Defence Research", vac: 181 },
  { id: "g27", name: "NIC Scientist 'B' / Scientific Assistant", org: "NIELIT / NIC", posts: ["Scientist B", "Scientific / Technical Assistant"], qual: { min: 3, any: ["btech_cse", "btech_it", "btech_ece", "btech_aids", "mca", "msc", "mtech", "bsc_cs", "bca"], text: "B.E./B.Tech, MCA or M.Sc (CS/IT/ECE)" }, age: [21, 30], skills: ["data structures", "networking", "dbms", "python", "java", "network security"], pay: "Level 10 / Level 6", sector: "e-Governance", vac: 598 },
  { id: "g28", name: "PSU Engineer Trainee via GATE (BHEL / NTPC / ONGC / IOCL / PGCIL)", org: "Maharatna PSUs", posts: ["Engineer Trainee", "Graduate Trainee", "Executive Trainee"], qual: { min: 3, any: ["btech_mech", "btech_eee", "btech_ece", "btech_civil", "btech_chem", "btech_cse", "btech_it", "mtech"], text: "B.E./B.Tech (65%) + GATE" }, age: [18, 27], skills: ["power systems", "manufacturing", "circuit design", "quality control", "plc", "site supervision"], pay: "E2 (₹50,000–1,60,000)", sector: "Public Sector Undertakings", vac: 1200 },
  { id: "g29", name: "National Defence Academy (NDA)", org: "UPSC", posts: ["Army Wing", "Navy Wing", "Air Force Wing (Officer Cadet)"], qual: { min: 2, any: ["12th_sci", "12th_com", "12th_arts"], text: "12th pass (PCM for Navy/AF)" }, age: [16, 19], noRelax: true, skills: ["quantitative aptitude", "english", "physical fitness", "general awareness"], pay: "Stipend → Lieutenant", sector: "Defence", vac: 406 },
  { id: "g30", name: "AFCAT (Air Force Common Admission Test)", org: "Indian Air Force", posts: ["Flying Branch", "Ground Duty (Technical)", "Ground Duty (Non-Technical)"], qual: { min: 3, text: "Graduate (60%) / B.E. for Technical" }, age: [20, 26], noRelax: true, skills: ["reasoning", "english", "physical fitness", "quantitative aptitude"], pay: "Flying Officer (₹56,100+)", sector: "Defence", vac: 317 },
  { id: "g31", name: "Indian Navy SSC Officer (IT / Executive)", org: "Indian Navy", posts: ["SSC IT Officer", "SSC General Service", "Naval Architect"], qual: { min: 3, any: ["btech_cse", "btech_it", "btech_ece", "btech_mech", "mca", "mtech", "bsc_cs"], text: "B.E./B.Tech / MCA (60%)" }, age: [20, 24], noRelax: true, skills: ["networking", "physical fitness", "leadership", "data structures"], pay: "Sub-Lieutenant (₹56,100+)", sector: "Defence", vac: 250 },
  { id: "g32", name: "Indian Army Technical Graduate Course (TGC)", org: "Indian Army", posts: ["Lieutenant (Technical Arms)"], qual: { min: 3, any: ["btech_cse", "btech_it", "btech_ece", "btech_eee", "btech_mech", "btech_civil", "btech_aero"], text: "B.E./B.Tech" }, age: [20, 27], noRelax: true, skills: ["physical fitness", "leadership", "problem solving"], pay: "Lieutenant (₹56,100+)", sector: "Defence", vac: 30 },
  { id: "g33", name: "State PSC Combined Civil Services (Group 1 / 2)", org: "State Public Service Commissions", posts: ["Deputy Collector", "DSP", "Tahsildar", "Commercial Tax Officer", "Block Development Officer"], qual: { min: 3, text: "Any graduate" }, age: [21, 37], skills: ["general awareness", "current affairs", "english", "communication"], pay: "State Pay Level 9–10", sector: "State Govt", vac: 2500 },
  { id: "g34", name: "State Police Sub-Inspector", org: "State Police Recruitment Boards", posts: ["Sub-Inspector (Civil)", "Sub-Inspector (Armed)"], qual: { min: 3, text: "Any graduate" }, age: [20, 28], skills: ["physical fitness", "general awareness", "reasoning", "leadership"], pay: "State Pay Level 6", sector: "Police", vac: 3000 },
  { id: "g35", name: "KVS / NVS PGT (Post Graduate Teacher)", org: "Kendriya / Navodaya Vidyalaya", posts: ["PGT – Physics / Chemistry / Maths / English / Computer Science / Commerce"], qual: { min: 4, any: ["bed"], text: "Master's degree + B.Ed" }, needAll: true, age: [18, 40], skills: ["lesson planning", "classroom management", "curriculum development", "communication"], pay: "Level 8 (₹47,600+)", sector: "Education", vac: 1409 },
  { id: "g36", name: "KVS / NVS TGT (Trained Graduate Teacher)", org: "Kendriya / Navodaya Vidyalaya", posts: ["TGT – Maths / Science / English / Social Studies / Hindi"], qual: { min: 3, any: ["bed"], text: "Graduate + B.Ed + CTET" }, age: [18, 35], skills: ["lesson planning", "classroom management", "communication"], pay: "Level 7 (₹44,900+)", sector: "Education", vac: 3176 },
  { id: "g37", name: "KVS PRT (Primary Teacher)", org: "Kendriya Vidyalaya", posts: ["Primary Teacher"], qual: { min: 2, any: ["deled", "bed"], text: "12th + D.El.Ed (or B.Ed) + CTET" }, age: [18, 30], skills: ["lesson planning", "classroom management", "communication"], pay: "Level 6 (₹35,400+)", sector: "Education", vac: 6414 },
  { id: "g38", name: "UGC NET – Assistant Professor", org: "NTA / Universities", posts: ["Assistant Professor", "Junior Research Fellow (JRF)"], qual: { min: 4, text: "Master's degree (55%)" }, age: [21, 65], skills: ["research", "communication", "curriculum development", "presentation"], pay: "Academic Level 10 (₹57,700+)", sector: "Higher Education", vac: 1000 },
  { id: "g39", name: "AIIMS Nursing Officer (NORCET)", org: "AIIMS", posts: ["Nursing Officer (Staff Nurse Grade II)"], qual: { min: 3, any: ["bsc_nursing"], text: "B.Sc Nursing / GNM" }, age: [18, 30], skills: ["patient care", "emergency care", "communication"], pay: "Level 7 (₹44,900+)", sector: "Health", vac: 3055 },
  { id: "g40", name: "Pharmacist (ESIC / Railways / State Health)", org: "Central & State Health Services", posts: ["Pharmacist Grade II", "Drug Inspector"], qual: { min: 2.5, any: ["bpharm", "dpharm"], text: "D.Pharm / B.Pharm" }, age: [18, 30], skills: ["pharmacology", "compliance", "patient care"], pay: "Level 5", sector: "Health", vac: 410 },
  { id: "g41", name: "Civil Judge (Junior Division) – Judicial Services", org: "State High Courts / PSCs", posts: ["Civil Judge", "Judicial Magistrate First Class"], qual: { min: 3, any: ["llb", "llm"], text: "LLB" }, age: [21, 35], skills: ["legal research", "drafting", "litigation", "contract law"], pay: "₹77,840+ basic", sector: "Judiciary", vac: 450 },
  { id: "g42", name: "FCI Manager (General / Accounts / Technical)", org: "Food Corporation of India", posts: ["Manager (General)", "Manager (Accounts)", "Manager (Technical)", "Manager (Hindi)"], qual: { min: 3, any: ["ca", "cma", "bcom", "mcom", "bsc_agri", "btech_civil", "btech_mech", "btech_eee", "mba", "ba", "bsc"], text: "Graduate (60%) / CA / B.Sc Agri / B.E." }, age: [21, 28], skills: ["accounting", "supply chain", "agronomy", "general awareness"], pay: "₹40,000–1,40,000", sector: "PSU", vac: 113 },
  { id: "g43", name: "India Post Gramin Dak Sevak (GDS)", org: "India Post", posts: ["Branch Postmaster", "Assistant Branch Postmaster", "Dak Sevak"], qual: { min: 1, text: "10th pass (Maths & English)" }, age: [18, 40], skills: ["communication", "english", "customer service"], pay: "₹10,000–₹29,380 (TRCA)", sector: "Postal", vac: 44228 },
  { id: "g44", name: "Indian Statistical Service / Indian Economic Service", org: "UPSC", posts: ["Junior Time Scale – ISS", "Junior Time Scale – IES (Economic)"], qual: { min: 4, any: ["msc", "ma"], text: "PG in Statistics / Economics / Mathematics" }, age: [21, 30], skills: ["statistics", "research", "data analysis", "r"], pay: "Level 10", sector: "Central Services", vac: 47 },
  { id: "g45", name: "CA / Accounts Officer (CAG, PSUs)", org: "CAG / PSUs", posts: ["Assistant Audit Officer", "Accounts Officer"], qual: { min: 3, any: ["ca", "cma", "bcom", "mcom", "mba"], text: "B.Com / CA / CMA / MBA (Finance)" }, age: [18, 30], skills: ["accounting", "auditing", "taxation", "excel"], pay: "Level 8", sector: "Audit & Accounts", vac: 220 },
  { id: "g46", name: "Agriculture Field Officer (IBPS SO)", org: "IBPS", posts: ["Agriculture Field Officer (Scale I)"], qual: { min: 3, any: ["bsc_agri"], text: "B.Sc Agriculture / Horticulture" }, age: [20, 30], skills: ["agronomy", "banking", "communication"], pay: "₹48,480+ basic", sector: "Banking", vac: 500 },
  { id: "g47", name: "AAI Junior Executive (ATC / IT / Engineering)", org: "Airports Authority of India", posts: ["Junior Executive – Air Traffic Control", "Junior Executive – IT", "Junior Executive – Electrical"], qual: { min: 3, any: ["btech_cse", "btech_it", "btech_ece", "btech_eee", "btech_civil", "bsc", "mca"], text: "B.Sc (Physics & Maths) or B.E./B.Tech" }, age: [18, 27], skills: ["communication", "networking", "power systems", "english"], pay: "E1 (₹40,000–1,40,000)", sector: "Aviation PSU", vac: 976 },
  { id: "g48", name: "Lab / Scientific Assistant (CSIR / State Labs)", org: "CSIR Labs", posts: ["Technical Assistant", "Junior Scientific Assistant"], qual: { min: 3, any: ["bsc", "msc", "btech_chem", "bpharm", "diploma_eng"], text: "B.Sc / Diploma in relevant science" }, age: [18, 28], skills: ["chemistry lab", "research", "quality control"], pay: "Level 6", sector: "Research", vac: 120 },
];

// ------------------------------------------------------- SAMPLE RESUMES -----
const SAMPLE_RESUMES = {
  fresher: `Priya Sharma
Email: priya.sharma.demo@example.com | Phone: +91 98765 43210 | LinkedIn: linkedin.com/in/priya-demo
DOB: 14/03/2003 | Category: OBC

SUMMARY
Final-year Computer Science student passionate about building AI-powered web applications.

EDUCATION
B.Tech in Computer Science and Engineering, ABC Institute of Technology, 2021 - 2025, CGPA 8.4
12th (PCM), State Board, 2021 - 91%

SKILLS
Python, Java, JavaScript, React, HTML, CSS, SQL, MySQL, Git, Machine Learning, Pandas, Data Structures

PROJECTS
Smart Resume Analyzer - Built a resume parser using Python and spaCy (NLP) that extracts skills from 200+ resumes.
Campus Event Portal - Developed a React and Node.js website used by 1,500 students.

INTERNSHIP
Web Development Intern, XYZ Startup, Jun 2024 - Aug 2024
I was responsible for fixing bugs and making the UI better.

CERTIFICATIONS
Python for Data Science (NPTEL), AWS Cloud Practitioner Essentials
`,
  mid: `Rahul Verma
rahul.verma.demo@example.com | +91 91234 56789
Age: 29 | Category: General

PROFESSIONAL SUMMARY
Data Scientist with 5 years of experience building machine learning models for fintech and e-commerce.

EXPERIENCE
Data Scientist, FinEdge Analytics, Jan 2022 - Present
- Built credit-risk models with Python, scikit-learn and XGBoost, reducing default rate by 18%.
- Deployed NLP pipelines (BERT) on AWS using Docker, serving 2M requests per month.
Data Analyst, ShopKart Pvt Ltd, Jul 2020 - Dec 2021
- Created Power BI and Tableau dashboards for 40+ stakeholders; automated SQL reports saving 10 hrs/week.

EDUCATION
M.Sc Statistics, University of Pune, 2018 - 2020
B.Sc Mathematics, Fergusson College, 2015 - 2018

SKILLS
Python, SQL, Machine Learning, Deep Learning, TensorFlow, PyTorch, NLP, Statistics, Pandas, Power BI, Tableau, Excel, AWS, Docker, Git, Stakeholder Management, Communication
`,
  senior: `Anita Krishnan
anita.k.demo@example.com | +91 99887 76655 | Mumbai
Age: 47

EXECUTIVE PROFILE
Business leader with 22 years of experience in operations, strategy and P&L management across FMCG and manufacturing. Led teams of 2,000+ people and grew revenue from ₹800 Cr to ₹2,400 Cr.

EXPERIENCE
Chief Operating Officer, Bharat Consumer Goods Ltd, 2017 - Present
- Owned P&L of ₹2,400 Cr; led business strategy, supply chain transformation and change management.
- Reported to the Board of Directors; drove 2 acquisitions (M&A) and corporate governance.
General Manager - Operations, Apex Foods, 2010 - 2017
- Ran 4 plants; Lean Six Sigma programme cut costs by 12%.
Plant Manager, Apex Foods, 2004 - 2010
Production Engineer, Delta Manufacturing, 2002 - 2004

EDUCATION
MBA (Operations & Strategy), IIM, 2002
B.E. Mechanical Engineering, 1998 - 2002

SKILLS
Leadership, Strategic Planning, Business Strategy, P&L Management, Operations Management, Supply Chain, Team Management, Budgeting, Stakeholder Management, Board Management, Fundraising, Lean Six Sigma, Negotiation
`,
};

// candidate pool for the recruiter dashboard
const CANDIDATE_POOL = [
  `Arjun Mehta\narjun.demo@example.com | +91 90000 11111\nAge: 24\nB.Tech Information Technology 2019 - 2023\nSoftware Engineer, CodeNest, Jul 2023 - Present\nSkills: Java, Spring Boot, SQL, REST API, Git, Docker, Data Structures, AWS`,
  `Sneha Iyer\nsneha.demo@example.com | +91 90000 22222\nAge: 27\nM.Tech Computer Science 2020 - 2022\nB.Tech Computer Science 2016 - 2020\nML Engineer, VisionAI Labs, 2022 - Present\nSkills: Python, Machine Learning, Deep Learning, PyTorch, TensorFlow, NLP, Docker, AWS, SQL`,
  `Mohammed Faiz\nfaiz.demo@example.com | +91 90000 33333\nAge: 22\nBCA 2021 - 2024\nSkills: HTML, CSS, JavaScript, React, Git, Figma`,
  `Kavya Reddy\nkavya.demo@example.com | +91 90000 44444\nAge: 31\nMBA Finance 2016 - 2018\nB.Com 2013 - 2016\nFinancial Analyst, Capital Partners, 2018 - Present\nSkills: Financial Analysis, Financial Modeling, Excel, Power BI, Budgeting, SAP, Stakeholder Management`,
  `Vikram Singh\nvikram.demo@example.com | +91 90000 55555\nAge: 35\nB.E. Computer Engineering 2008 - 2012\nSenior Software Engineer, CloudScale, 2016 - Present\nSoftware Engineer, Infra Systems, 2012 - 2016\nSkills: System Design, Java, Python, Kubernetes, Docker, AWS, Terraform, CI/CD, Leadership, Agile`,
  `Divya Nair\ndivya.demo@example.com | +91 90000 66666\nAge: 23\nB.Sc Computer Science 2020 - 2023\nData Analyst Intern, InsightCo, Jan 2024 - Jun 2024\nSkills: SQL, Excel, Power BI, Tableau, Python, Pandas, Statistics, Communication`,
  `Rohan Das\nrohan.demo@example.com | +91 90000 77777\nAge: 26\nB.Tech Electronics and Communication 2016 - 2020\nEmbedded Engineer, ChipWorks, 2020 - Present\nSkills: Embedded C, Microcontrollers, IoT, PCB Design, C, Python, Linux`,
  `Fatima Sheikh\nfatima.demo@example.com | +91 90000 88888\nAge: 29\nMBA HR 2018 - 2020\nBA Psychology 2015 - 2018\nHR Business Partner, PeopleFirst, 2020 - Present\nSkills: Recruitment, Employee Relations, Performance Management, Payroll, HR Analytics, Communication, Excel`,
  `Aditya Kulkarni\naditya.demo@example.com | +91 90000 99999\nAge: 25\nB.Tech Mechanical 2017 - 2021\nDesign Engineer, AutoParts Ltd, 2021 - Present\nSkills: SolidWorks, CATIA, AutoCAD, ANSYS, Manufacturing, Quality Control`,
  `Neha Gupta\nneha.demo@example.com | +91 90000 10101\nAge: 28\nB.Tech Computer Science 2014 - 2018\nFull Stack Developer, WebCraft, 2018 - Present\nSkills: JavaScript, TypeScript, React, Node.js, Express, MongoDB, SQL, REST API, Git, Docker`,
];

// learning resources for roadmap
const RESOURCES = {
  default: ["Coursera / edX specialisation", "NPTEL course (free, certificate)", "YouTube crash course + hands-on mini-project"],
  "python": ["Python for Everybody (Coursera)", "NPTEL – Programming in Python", "Build 3 automation scripts"],
  "react": ["React official docs (react.dev)", "freeCodeCamp Front End Libraries", "Build a portfolio site in React"],
  "machine learning": ["Andrew Ng – Machine Learning Specialization", "Kaggle Learn: Intro to ML", "Complete 2 Kaggle competitions"],
  "deep learning": ["Deep Learning Specialization (Coursera)", "fast.ai Practical Deep Learning", "Train a CNN on a public dataset"],
  "sql": ["SQLBolt / Mode SQL tutorial", "LeetCode SQL 50", "Design a database for a mini-project"],
  "aws": ["AWS Cloud Practitioner → Solutions Architect Associate", "Deploy an app on EC2 + S3", "AWS Skill Builder labs"],
  "docker": ["Docker official Getting Started", "Containerise your project", "Docker Compose multi-service app"],
  "kubernetes": ["Kubernetes basics (kubernetes.io)", "CKAD prep course", "Deploy on Minikube"],
  "system design": ["System Design Primer (GitHub)", "Designing Data-Intensive Applications (book)", "Mock design interviews"],
  "data structures": ["Striver / NeetCode DSA sheet", "LeetCode 150 problems", "Weekly contests"],
  "power bi": ["Microsoft Learn – PL-300 path", "Build 3 dashboards from public data"],
  "financial modeling": ["CFI Financial Modeling course", "Model 3 listed companies (DCF)"],
  "leadership": ["Lead a cross-functional initiative", "Executive leadership programme (IIM / ISB)", "Mentor 2 juniors"],
  "board management": ["Independent Director certification (IICA)", "Corporate governance course"],
  "quantitative aptitude": ["R.S. Aggarwal Quantitative Aptitude", "Daily 30 mock questions", "Previous-year papers"],
  "reasoning": ["A Modern Approach to Verbal & Non-Verbal Reasoning", "Daily puzzles practice"],
  "general awareness": ["Daily newspaper (The Hindu / Indian Express)", "Monthly current-affairs digest", "Lucent's General Knowledge"],
  "physical fitness": ["Daily 5 km run", "Strength & endurance training plan", "NCC / sports participation"],
};
