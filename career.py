"""Career tracks and practical exercises used by the roadmap."""

# Each exercise names an artifact a student can log as evidence.
CAREER_EXERCISES = {
    'Finance': {
        'Financial modelling': 'Build a three-statement forecast with a downside scenario',
        'Valuation': 'Build a DCF with a two-variable sensitivity table',
        'Excel': 'Build an Excel model sheet with five formula checks',
        'Financial accounting': 'Reconcile net income to operating cash flow for one company',
        'Power BI': 'Build a Power BI margin dashboard with three variance drivers',
        'Business analysis': 'Write a one-page recommendation using three financial KPIs',
    },
    'Consulting': {
        'Problem solving': 'Build an issue tree with three hypotheses for a profitability case',
        'Excel': 'Build an Excel market-sizing model with three tested assumptions',
        'PowerPoint': 'Build a five-slide client deck with one evidence-backed recommendation',
        'Market research': 'Compare three competitors in a one-page market entry brief',
        'Case interviews': 'Complete one timed mock case and write down three improvements',
        'Stakeholder communication': 'Write a client update with two decisions and their owners',
    },
    'Marketing': {
        'Market research': 'Compare three competitors and define one underserved segment',
        'Digital marketing': 'Map a funnel and propose one experiment for its largest drop-off',
        'SEO': 'Audit five pages and prioritize three measurable SEO fixes',
        'Brand strategy': 'Write a positioning statement and compare it with two competing brands',
        'Data analysis': 'Compare conversion rates by channel and explain one outlier',
        'Campaign planning': 'Write a campaign brief with a channel mix, budget and three KPIs',
    },
    'Analytics': {
        'Excel': 'Build an Excel pivot-table dashboard with three data-quality checks',
        'SQL': 'Write five SQL queries covering joins, aggregation and a window function',
        'Python': 'Build a Python notebook that cleans a dataset and charts two trends',
        'Power BI': 'Build a Power BI dashboard with three measures and one drill-down',
        'Statistics': 'Test one hypothesis and explain the confidence interval in a short note',
        'Data storytelling': 'Turn three charts into a one-page decision brief',
    },
    'Operations': {
        'Process improvement': 'Map a process and quantify time lost at its main bottleneck',
        'Excel': 'Build an Excel capacity model and test two demand scenarios',
        'Supply chain': 'Compare reorder points under three demand and lead-time scenarios',
        'Project management': 'Build a four-week project plan with owners and dependencies',
        'Lean thinking': 'Use a five-whys analysis to propose one measurable process change',
        'Data analysis': 'Build a Pareto chart and quantify the two largest delay drivers',
    },
    'General Management': {
        'Leadership': 'Run a team retrospective and document two changes with owners',
        'Strategy': 'Compare two growth options and write a one-page decision memo',
        'Communication': 'Record a three-minute update covering a decision, risk and next step',
        'Excel': 'Build an Excel scorecard with targets and actuals for four KPIs',
        'Project management': 'Create a project charter with three milestones and success measures',
        'Financial literacy': 'Explain three financial ratios using one company’s annual report',
    },
    'Product Management': {
        'Product discovery': 'Summarize three user interviews and draft one problem statement',
        'Product analytics': 'Build a funnel and identify its biggest conversion drop-off',
        'Prioritization': 'Score five feature ideas and defend one trade-off',
        'Experimentation': 'Write an A/B test brief with a hypothesis, metric and guardrail',
        'Roadmapping': 'Build a quarterly roadmap with three outcomes and success metrics',
        'Stakeholder communication': 'Write a one-page product proposal with two decisions for stakeholders',
    },
}
CAREER_SKILLS = {track: list(exercises) for track, exercises in CAREER_EXERCISES.items()}
LEGACY_AREAS = {'Leadership': 'General Management', 'General': 'General Management'}
ACADEMIC_STAGES = ('MBA Year 1', 'MBA Year 2', 'Recent graduate')
EXPERIENCE_LEVELS = ('No prior work experience', 'Internship or project experience', 'Full-time work experience')
MILESTONES = ('Exploring roles', 'Internship applications', 'Final placements', 'Career switch')


def recommend_steps(user, track, gaps):
    exercises = CAREER_EXERCISES[track]
    # A named target skill in the goal takes priority when evidence is missing.
    goal = user['goal'].casefold()
    prioritized = sorted(gaps, key=lambda skill: skill.casefold() not in goal)
    role = user['target_role'] or track
    context = f'Tailor it to {role}'
    if user['preferred_industry']:
        context += f' in {user["preferred_industry"]}'
    experience = user['experience']
    if experience in EXPERIENCE_LEVELS[1:]:
        context += ' using an internship, project or work example you can discuss'
    else:
        context += ' using a campus project or public case'
    context += '.'
    hours = user['weekly_hours']
    milestone = user['milestone']
    if hours is not None:
        context += f' Start with a {min(hours * 60, 60)}-minute block.'
    if milestone in MILESTONES[1:]:
        context += f' Save the output for your {milestone.lower()} preparation.'
    elif user['academic_stage'] == ACADEMIC_STAGES[0]:
        context += ' Ask a classmate to review the first draft.'
    steps = [
        {'title': exercises[skill], 'detail': context, 'skill': skill}
        for skill in prioritized[:(2 if hours is not None and hours <= 2 else 3)]
    ]
    if steps:
        return steps
    return [{
        'title': 'Prepare one portfolio case study with a measurable outcome',
        'detail': f'Choose two logged skills and explain how you used them to make a decision. {context}',
        'skill': 'Portfolio',
    }]
