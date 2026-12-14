import type { FundamentalsTopic, RoleId } from "@/lib/types";

// Phase 1 fake data: one topic per subject with a 4-level depth ladder (CLAUDE.md section 9).

const TOPICS: Record<string, FundamentalsTopic> = {
  DSA: {
    subject: "DSA",
    topic: "Hashing",
    levels: [
      { question: "What is a hash table?", goodReply: "Right.", nudge: "Think about how a key turns into a position in an array." },
      { question: "How are collisions handled?", goodReply: "Good.", nudge: "What happens when two keys land in the same slot?" },
      { question: "When would you pick a balanced BST over a hash map?", goodReply: "Okay.", nudge: "Think about ordering and worst-case guarantees." },
      { question: "An attacker can choose your keys. What can go wrong, and how do you defend against it?", goodReply: "Noted.", nudge: "Think about every key landing in one bucket." },
    ],
  },
  OOP: {
    subject: "OOP",
    topic: "Polymorphism",
    levels: [
      { question: "What is polymorphism?", goodReply: "Right.", nudge: "Think about one interface with many implementations." },
      { question: "How does runtime dispatch work under the hood in C++ or Java?", goodReply: "Good.", nudge: "Where does the program look up which method to call?" },
      { question: "When is composition better than inheritance?", goodReply: "Okay.", nudge: "Think about changing behaviour without changing the class tree." },
      { question: "A base class constructor calls a virtual method. What happens in C++ versus Java?", goodReply: "Noted.", nudge: "Think about which part of the object exists yet." },
    ],
  },
  DBMS: {
    subject: "DBMS",
    topic: "Indexing",
    levels: [
      { question: "What is an index?", goodReply: "Right.", nudge: "Think about how a database avoids reading every row." },
      { question: "Why a B+ tree rather than a hash index?", goodReply: "Good.", nudge: "Which one supports range queries?" },
      { question: "When would adding an index make a query slower?", goodReply: "Okay.", nudge: "Think about writes, and about low-selectivity columns." },
      { question: "You have an index on (city, age). Which of these can use it: WHERE age = 20, WHERE city = 'Pune', WHERE city = 'Pune' AND age > 20?", goodReply: "Noted.", nudge: "Think about the leftmost-prefix rule." },
    ],
  },
  OS: {
    subject: "OS",
    topic: "Processes and threads",
    levels: [
      { question: "What's the difference between a process and a thread?", goodReply: "Right.", nudge: "Think about what they share." },
      { question: "Why is a context switch between threads cheaper than between processes?", goodReply: "Good.", nudge: "Think about the address space and the TLB." },
      { question: "When would you use multiple processes instead of threads?", goodReply: "Okay.", nudge: "Think about isolation and crashes." },
      { question: "Two threads increment a shared counter a million times each. The result is less than two million. Why, and how do you fix it?", goodReply: "Noted.", nudge: "Think about read-modify-write." },
    ],
  },
  CN: {
    subject: "CN",
    topic: "TCP vs UDP",
    levels: [
      { question: "What is the difference between TCP and UDP?", goodReply: "Right.", nudge: "Think about reliability and ordering." },
      { question: "How does TCP's three-way handshake work, and why three steps?", goodReply: "Good.", nudge: "Both sides need to agree on sequence numbers." },
      { question: "Why do video calls often use UDP?", goodReply: "Okay.", nudge: "What matters more for live video: late data or lost data?" },
      { question: "A server has thousands of connections stuck in TIME_WAIT. Why, and is it a problem?", goodReply: "Noted.", nudge: "Think about which side closes first." },
    ],
  },
  "System design": {
    subject: "System design",
    topic: "Caching",
    levels: [
      { question: "What is a cache and why use one?", goodReply: "Right.", nudge: "Think about latency and load." },
      { question: "How does cache-aside work?", goodReply: "Good.", nudge: "Who loads the data on a miss?" },
      { question: "What are the trade-offs of write-through versus write-back?", goodReply: "Okay.", nudge: "Think about durability and latency." },
      { question: "A popular key expires and the database falls over. What happened and how do you prevent it?", goodReply: "Noted.", nudge: "Think about many requests missing at once." },
    ],
  },
  Statistics: {
    subject: "Statistics",
    topic: "Hypothesis testing",
    levels: [
      { question: "What is a p-value?", goodReply: "Right.", nudge: "It's a probability under some assumption." },
      { question: "What's the difference between type I and type II errors?", goodReply: "Good.", nudge: "Think false positive versus false negative." },
      { question: "Why is running 20 A/B tests and reporting the best one a problem?", goodReply: "Okay.", nudge: "Think about multiple comparisons." },
      { question: "Your test is significant but the effect is tiny. Should you ship?", goodReply: "Noted.", nudge: "Think about practical significance." },
    ],
  },
  "ML basics": {
    subject: "ML basics",
    topic: "Overfitting",
    levels: [
      { question: "What is overfitting?", goodReply: "Right.", nudge: "Compare training and test performance." },
      { question: "How does regularisation help?", goodReply: "Good.", nudge: "Think about penalising complexity." },
      { question: "When would you pick a simpler model even if it scores lower?", goodReply: "Okay.", nudge: "Think about interpretability and drift." },
      { question: "Validation accuracy is great but production accuracy is poor. What do you check first?", goodReply: "Noted.", nudge: "Think about leakage and distribution shift." },
    ],
  },
  "Digital electronics": {
    subject: "Digital electronics",
    topic: "Flip-flops",
    levels: [
      { question: "What is a flip-flop?", goodReply: "Right.", nudge: "Think about storing one bit." },
      { question: "How does a D flip-flop differ from a latch?", goodReply: "Good.", nudge: "Edge versus level triggered." },
      { question: "What are setup and hold times?", goodReply: "Okay.", nudge: "Think about when the input must be stable." },
      { question: "A signal crosses between two clock domains. What can go wrong and how do you fix it?", goodReply: "Noted.", nudge: "Think about metastability." },
    ],
  },
  C: {
    subject: "C",
    topic: "Pointers",
    levels: [
      { question: "What is a pointer?", goodReply: "Right.", nudge: "It holds an address." },
      { question: "What's the difference between an array and a pointer?", goodReply: "Good.", nudge: "Think about sizeof." },
      { question: "When would you use malloc instead of a stack array?", goodReply: "Okay.", nudge: "Think about lifetime and size." },
      { question: "A function returns a pointer to a local array. What happens?", goodReply: "Noted.", nudge: "Think about the stack frame." },
    ],
  },
};

const ROLE_SUBJECTS: Record<RoleId, string[]> = {
  "sde-intern": ["DSA", "OOP", "DBMS", "OS", "CN"],
  "sde-ft": ["DSA", "OOP", "DBMS", "OS", "CN"],
  backend: ["DBMS", "OS", "CN", "System design"],
  "data-ml": ["Statistics", "ML basics", "DBMS"],
  "core-ece": ["Digital electronics", "C", "OS"],
};

export function topicsForRole(role: RoleId): FundamentalsTopic[] {
  return ROLE_SUBJECTS[role].map((s) => TOPICS[s]);
}
