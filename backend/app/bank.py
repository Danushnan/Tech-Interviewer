"""Versioned skills and original practice questions. Bank IDs are immutable."""

SKILLS = {}
DIMENSIONS = {
    'relevance': 'Addresses the question and selects relevant information.',
    'clarity': 'Explains ideas in language the interviewer can follow.',
    'structure': 'Organises the answer in a logical sequence appropriate to the question.',
    'evidence': 'Supports claims with specific examples or details.',
    'contribution': 'Distinguishes personal decisions and actions from the team’s work.',
    'outcome': 'Describes an honest outcome and reflects on what was learned.',
    'reasoning': 'Explains why an approach fits, including important assumptions.',
    'correctness': 'Uses accurate concepts and identifies material errors or omissions.',
    'tradeoffs': 'Identifies relevant alternatives and explains their costs and benefits.',
    'consistency': 'Connects the answer to confirmed experience without inventing details.',
}
ANCHORS = {
    1: 'Limited evidence',
    2: 'Partial demonstration with substantial gaps',
    3: 'Adequate demonstration',
    4: 'Strong demonstration with minor gaps',
    5: 'Clear, specific and well-supported demonstration',
}
COMMUNICATION = {
    'relevance': 'answer-relevance',
    'clarity': 'answer-clarity',
    'structure': 'answer-structure',
    'evidence': 'specificity',
    'reasoning': 'reasoning',
}


def register(category, definitions):
    for definition in definitions.strip().splitlines():
        key, name, dimension, description = definition.split('|')
        SKILLS[key] = dict(
            id=key,
            name=name,
            category=category,
            description=description,
            rubric=DIMENSIONS[dimension],
            dimension=dimension,
        )


register(
    'Behavioural',
    """
self-introduction|Self-introduction|structure|Introduce your background and connect it to the opportunity.
role-motivation|Motivation for the role|relevance|Connect role responsibilities to genuine interests.
company-motivation|Motivation for the company|evidence|Explain interest using company information you have verified.
teamwork|Teamwork|contribution|Describe how you worked with others towards a shared goal.
leadership|Leadership and ownership|contribution|Explain a situation where you took responsibility.
conflict|Conflict resolution|reasoning|Explain how you understood and resolved a disagreement.
problem-solving|Problem-solving|reasoning|Describe how you defined and investigated a problem.
adaptability|Adaptability|contribution|Show how you changed your approach when constraints shifted.
setbacks|Handling setbacks|outcome|Describe how you responded and what you learned.
receiving-feedback|Receiving feedback|outcome|Show how feedback changed your later work.
time-management|Time management|reasoning|Explain how you prioritised competing work.
impact|Communication of impact|outcome|Explain what changed and what evidence you have.
star|STAR answer structure|structure|Connect the situation, task, action and result.
""",
)
register(
    'CV and experience',
    """
projects|Explaining personal projects|clarity|Explain the purpose, architecture and boundaries of a real project.
technical-decisions|Explaining technical decisions|reasoning|Explain why you chose one design or implementation approach.
individual-contribution|Describing individual contributions|contribution|Identify the parts that you personally designed or delivered.
challenges|Discussing challenges|reasoning|Explain an obstacle and how you investigated it.
trade-offs|Explaining trade-offs|tradeoffs|Compare realistic alternatives within the project constraints.
achievements|Communicating achievements|evidence|Describe a concrete achievement and what supports it.
lessons|Reflecting on lessons learned|outcome|Translate an experience into a change you would make.
job-alignment|Connecting experience to job requirements|consistency|Connect confirmed experience to an actual role requirement.
""",
)
register(
    'Technical concepts',
    """
programming|Programming fundamentals|correctness|Explain the behaviour of core programming constructs.
data-structures|Data structures|correctness|Choose collections that fit access and ordering requirements.
algorithms|Algorithms|correctness|Explain a sound approach and how it handles edge cases.
complexity|Complexity analysis|reasoning|Explain how time and memory change with input size.
debugging|Debugging|reasoning|Use symptoms, hypotheses and evidence to narrow down a fault.
engineering|Software engineering fundamentals|reasoning|Reason about maintenance, interfaces and delivery practices.
testing|Testing|correctness|Choose useful tests and explain coverage and limitations.
databases|Databases|correctness|Explain storage, querying and data integrity concepts.
system-design|System design fundamentals|tradeoffs|Design a small service around requirements and failure modes.
role-knowledge|Role-specific technical knowledge|reasoning|Apply technical concepts to the target role’s responsibilities.
""",
)
register(
    'Interview communication',
    """
answer-relevance|Answer relevance|relevance|Answer the question asked and prioritise the main point.
answer-clarity|Answer clarity|clarity|Explain terms, decisions and examples clearly.
answer-structure|Answer structure|structure|Organise the answer into an easy-to-follow sequence.
specificity|Specificity and evidence|evidence|Ground claims in concrete details.
reasoning|Reasoning|reasoning|Connect assumptions and evidence to a conclusion.
conciseness|Conciseness|relevance|Provide enough detail while keeping the main point visible.
""",
)


QUESTIONS = {}
for line in """
intro|self-introduction|starter|Tell me about yourself and what brought you to software engineering.|Connect your present focus, a relevant experience and your immediate goal.
motivation|role-motivation|starter|Which responsibility in this role interests you most?|Name one responsibility and connect it to something you want to do.
company|company-motivation|starter|What would you want to learn about this team before deciding to join?|Discuss one verified detail or identify what you would research.
team-disagreement|conflict|standard|Tell me about a disagreement in a team and how you handled it.|Explain both perspectives, your intervention and what changed.
team-support|teamwork|starter|Tell me about a time your team depended on you to finish something.|Identify your part, how you coordinated and the outcome.
team-handoff|teamwork|standard|Describe how you handed work over to someone who was unfamiliar with it.|Explain what they needed, what you prepared and how you checked understanding.
ownership|leadership|standard|Describe a time you took responsibility for a problem nobody owned.|Explain how you noticed it, acted and involved others.
initiative|leadership|standard|What is one improvement you proposed without being asked?|Explain your motivation and how you brought others along.
ambiguous|problem-solving|standard|Describe a problem you solved when the requirements were unclear.|Explain how you reduced uncertainty and validated the result.
priorities|time-management|standard|Tell me about two deadlines that competed for your time.|Explain your prioritisation criteria and who you kept informed.
scope-change|adaptability|standard|Tell me about a time the requirements changed halfway through your work.|Explain the shift, the decision you made and its effect.
mistake|setbacks|starter|What is a mistake you made in a project and what did you learn from it?|Take responsibility, describe the correction and show a later change.
blocked|setbacks|standard|Tell me about a plan that failed after you had already invested significant effort.|Explain the signals that changed your mind and how you recovered.
feedback|receiving-feedback|starter|Tell me about feedback that changed the way you work.|Describe the behaviour you changed and what happened next.
feedback-disagree|receiving-feedback|standard|How have you responded to feedback you initially disagreed with?|Show how you checked the underlying concern and what you changed.
impact-story|impact|standard|Describe an improvement you made and how you knew it helped.|Use an honest outcome, measurement or observation.
star-example|star|starter|Tell me about a situation where you had to deliver with limited resources.|Set the situation and task briefly before explaining your action and result.
prioritise-quality|time-management|standard|When have you had to choose what to cut to meet a deadline?|Show what you preserved, what you postponed and why.
learning-shift|adaptability|starter|When did you have to learn a tool quickly to deliver a piece of work?|Show how you learned enough, verified it and asked for help.
relevance-update|answer-relevance|starter|Give a short update on a piece of work that fell behind schedule.|Lead with the issue, its impact and the next step.
concise-example|conciseness|standard|Summarise your most relevant experience in two or three sentences.|Choose one experience and keep its relevance obvious.
project-overview|projects|starter|Walk me through a project you are proud of.|Describe the user problem, the main components and what you delivered.
project-walkthrough|projects|standard|Take me through one request or interaction in a project you built.|Explain the sequence, boundaries and important design choices.
project-decision|technical-decisions|standard|What was the most consequential technical decision in a project you built?|Explain the constraints, alternatives and why you chose your approach.
project-simplify|technical-decisions|standard|Where did you deliberately choose a simpler design in a project?|Explain what the simpler design gave you and what it left out.
project-contribution|individual-contribution|starter|In a shared project, which part was your responsibility and how did you deliver it?|Separate your own work from the group’s and include a deliverable.
project-code|individual-contribution|standard|Describe one part of a project that you could confidently maintain yourself.|Explain what you implemented and how you would change it.
project-challenge|challenges|standard|Describe a difficult technical issue you faced while building a project.|Give the symptom, investigation, decisive evidence and outcome.
project-constraint|challenges|standard|What constraint threatened the success of a project and how did you work within it?|Explain the constraint, its impact and the response.
project-tradeoff|trade-offs|standard|What alternatives did you consider before settling on a project's design?|Compare alternatives based on actual constraints.
project-debt|trade-offs|stretch|What technical debt did you knowingly accept and when would you address it?|Explain the short-term benefit, risks and a trigger for revisiting it.
project-achievement|achievements|starter|What is one project outcome you can substantiate?|Give a real outcome and the evidence you have for it.
project-test-outcome|achievements|standard|How did you decide whether a feature you shipped was useful?|Explain the signal you collected and its limitations.
project-redo|lessons|standard|If you could start one project again, what would you do differently?|Connect a specific lesson to a practical change.
project-learn|lessons|starter|What did a project teach you about working with other engineers?|Use an example and explain how it affected a later decision.
cv-alignment|job-alignment|standard|Which past experience best prepares you for a responsibility in this job?|Use an actual requirement, your experience and a concrete connection.
cv-gap|job-alignment|standard|Which responsibility in this role would be newest to you and how would you approach it?|Identify transferable experience and a realistic learning step.
cv-evidence|specificity|starter|Tell me about a time a small change you made had a noticeable effect.|Specify what you did and what evidence shows it helped.
cv-explain|answer-clarity|starter|Explain a project dependency you chose to someone new to the project.|Define what it does and why the project needs it.
cv-structure|answer-structure|starter|Describe the problem, approach and result of one project in that order.|Make each part distinct while keeping the story connected.
array-hash|data-structures|starter|When would you choose a hash map over an array?|Compare key lookup, ordered traversal, memory and expected complexity.
print-queue|data-structures|starter|What data structure would you use to handle print jobs in arrival order?|Explain FIFO and how priority would affect the choice.
undo-stack|data-structures|starter|How would you represent undo and redo operations in a basic editor?|Explain two stacks and what happens after a new edit.
range-queries|data-structures|stretch|How would you serve many range-sum queries over a fixed list?|Explain prefix sums and discuss updates as a different constraint.
duplicates-list|algorithms|starter|How would you find duplicate values in a list?|Give a hash-set or sort-based approach and clarify the output.
binary-search-explain|algorithms|standard|Explain binary search and what must be true of its input.|Describe sorted input, halving, termination and missing values.
merge-lists|algorithms|standard|How would you merge two sorted lists into one sorted list?|Walk through two pointers, exhaustion and time complexity.
graph-schedule|algorithms|stretch|How would you detect whether dependent tasks can all be scheduled?|Model a directed graph and explain how a cycle prevents scheduling.
nested-loop|complexity|starter|How would you estimate the work done by a nested loop?|Describe what each loop depends on and derive the growth rate.
stream-memory|complexity|standard|How would memory limits change the way you analyse a large stream of events?|Compare streaming aggregation and storing all records.
mutable-state|programming|starter|What could go wrong if two functions share a mutable list?|Explain aliasing and when mutation or copying is appropriate.
errors|programming|starter|When should a function throw an error and when might it return a result representing failure?|Compare expected failures, caller responsibilities and clarity.
async-work|programming|standard|How can an asynchronous operation improve responsiveness?|Distinguish waiting for I/O from executing CPU work in parallel.
debug-latency|debugging|standard|How would you investigate a sudden increase in API response times?|Establish scope, gather timings, compare changes and test a hypothesis.
debug-intermittent|debugging|standard|How would you investigate a failure you cannot reproduce locally?|Capture evidence, compare environments and reduce the failing conditions.
debug-regression|debugging|starter|What would you do when a previously passing automated test starts failing?|Reproduce, isolate the change and distinguish test issues from product issues.
review-code|engineering|starter|What would you look for in a review of a new teammate's change?|Cover correctness, readability, tests and helpful feedback.
refactor-module|engineering|standard|How would you refactor a module used by several other teams?|Preserve contracts, test behaviours and stage the rollout.
test-api|testing|starter|How would you test a newly implemented booking API?|Include normal use, validation, boundaries and conflicting requests.
test-clock|testing|standard|How would you test behaviour that changes depending on today’s date?|Use an injectable clock, boundary dates and time zones.
test-mocks|testing|standard|When would you use a mock and when would you test against a real dependency?|Distinguish isolation and realistic integration behaviour.
db-index|databases|standard|How can a database index improve a query and when can it make work slower?|Explain lookup benefits, selectivity, storage and write cost.
db-transaction|databases|standard|Why might a room booking operation need a database transaction?|Explain atomicity and the significance of concurrent updates.
db-choice|databases|standard|What factors would you consider when choosing a database for a small product?|Discuss consistency, data shape, access patterns and operating complexity.
service-design|system-design|standard|How would you design a small appointment reminder service?|Clarify scheduling, retries, idempotency and failure visibility.
service-cache|system-design|stretch|How would you add caching to a read-heavy application?|Discuss keys, TTL, invalidation and stale reads.
service-limits|system-design|standard|What would you consider when accepting file uploads in a student portal?|Discuss size, validation, storage, access and processing failures.
role-api|role-knowledge|standard|How would you make an API contract clearer for another team that needs to use it?|Discuss documented inputs, responses, errors and versioning.
role-feature|role-knowledge|standard|How would you translate a broad product request into an engineering task you could verify?|Show clarification, scope, acceptance checks and feedback.
technical-reason|reasoning|standard|A small service has growing traffic. How would you decide whether to optimise or add capacity?|State assumptions, measure bottlenecks and compare costs.
""".strip().splitlines():
    key, skill_id, difficulty, title, expected = line.split('|')
    skill = SKILLS[skill_id]
    category = {
        'Behavioural': 'Behavioural',
        'CV and experience': 'CV & projects',
        'Technical concepts': 'Technical',
        'Interview communication': 'Technical'
        if key == 'technical-reason'
        else ('CV & projects' if key.startswith('cv-') else 'Behavioural'),
    }[skill['category']]
    special = key in {'intro', 'motivation', 'company', 'relevance-update', 'concise-example'}
    standard = {
        'Behavioural': ('relevance', 'structure', 'evidence', 'contribution', 'outcome', 'clarity'),
        'CV & projects': ('clarity', 'contribution', 'reasoning', 'outcome', 'consistency'),
        'Technical': ('correctness', 'reasoning', 'tradeoffs', 'clarity'),
    }
    rubric = dict.fromkeys(('relevance', 'clarity', 'structure') if special else standard[category])
    rubric[skill['dimension']] = None
    dimensions = {
        dim: list(
            dict.fromkeys(
                ([skill_id] if skill['dimension'] == dim else [])
                + ([COMMUNICATION[dim]] if dim in COMMUNICATION else [])
            )
        )
        for dim in rubric
    }
    follow_up = {
        'Behavioural': 'What did you personally do, and what happened as a result?',
        'CV & projects': 'Which decision was yours, and what alternative did you consider?',
        'Technical': 'What assumption would most affect the approach you described?',
    }[category]
    QUESTIONS[key] = dict(
        id=key,
        title=title,
        category=category,
        skill_ids=list(dict.fromkeys([skill_id] + [sid for ids in dimensions.values() for sid in ids])),
        difficulty=difficulty,
        expected=expected,
        rubric=dimensions,
        experience_levels=['Student / recent graduate', 'Early career', 'Career changer'],
        role_types=['Technology', 'Software engineering'],
        follow_up=follow_up,
        source='Prepwise original question bank',
        curated=True,
    )
