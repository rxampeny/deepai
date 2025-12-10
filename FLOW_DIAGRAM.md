# RAG System Flow Diagram

## Complete Query Processing Flow

```mermaid
sequenceDiagram
    participant User
    participant Frontend as Frontend<br/>(script.js)
    participant API as FastAPI<br/>(app.py)
    participant RAG as RAG System<br/>(rag_system.py)
    participant Session as Session Manager<br/>(session_manager.py)
    participant AI as AI Generator<br/>(ai_generator.py)
    participant Claude as Claude API<br/>(Anthropic)
    participant Tools as Tool Manager<br/>(search_tools.py)
    participant Vector as Vector Store<br/>(vector_store.py)
    participant Chroma as ChromaDB<br/>(Database)

    User->>Frontend: Types "What is MCP?"
    Frontend->>Frontend: Disable input, show loading
    Frontend->>API: POST /api/query<br/>{query, session_id}

    API->>Session: Check/Create session
    Session-->>API: session_id

    API->>RAG: query(query, session_id)

    RAG->>Session: get_conversation_history()
    Session-->>RAG: Previous messages or None

    RAG->>AI: generate_response()<br/>(query, history, tools)

    Note over AI,Claude: First Claude Call
    AI->>Claude: messages.create()<br/>+ system prompt<br/>+ conversation history<br/>+ available tools

    Claude-->>AI: Response: tool_use<br/>(wants to search)

    Note over AI,Tools: Tool Execution Phase
    AI->>Tools: execute_tool()<br/>("search_course_content")

    Tools->>Vector: search(query, course_name)

    Note over Vector,Chroma: Semantic Search
    Vector->>Vector: resolve_course_name("MCP")
    Vector->>Chroma: query()<br/>+ convert to embedding<br/>+ filter by course<br/>+ cosine similarity

    Chroma-->>Vector: Top 5 chunks<br/>(documents, metadata, distances)

    Vector-->>Tools: SearchResults<br/>(formatted chunks)

    Tools->>Tools: format_results()<br/>+ save sources
    Tools-->>AI: Formatted search results

    Note over AI,Claude: Second Claude Call
    AI->>Claude: messages.create()<br/>+ original query<br/>+ tool results<br/>+ conversation context

    Claude-->>AI: Final answer text

    AI-->>RAG: Generated response

    RAG->>Tools: get_last_sources()
    Tools-->>RAG: Source citations

    RAG->>Session: add_exchange()<br/>(question, answer)

    RAG-->>API: (answer, sources)

    API-->>Frontend: JSON Response<br/>{answer, sources, session_id}

    Frontend->>Frontend: Remove loading<br/>Render answer + sources<br/>Enable input

    Frontend-->>User: Display answer with sources
```

## Architecture Overview

```mermaid
graph TB
    subgraph "Frontend Layer"
        UI[Web Interface<br/>HTML/CSS/JS]
    end

    subgraph "API Layer"
        FastAPI[FastAPI Server<br/>app.py]
    end

    subgraph "RAG Core"
        RAGSystem[RAG System<br/>Orchestrator]
        SessionMgr[Session Manager<br/>Conversation History]
        AIGen[AI Generator<br/>Claude Integration]
    end

    subgraph "Search & Retrieval"
        ToolMgr[Tool Manager<br/>Tool Registry]
        SearchTool[Course Search Tool<br/>Query Executor]
        VectorStore[Vector Store<br/>Semantic Search]
    end

    subgraph "Storage Layer"
        ChromaDB[(ChromaDB<br/>Vector Database)]
        Collections{Collections}
        Catalog[course_catalog<br/>Metadata]
        Content[course_content<br/>Chunks + Embeddings]
    end

    subgraph "External Services"
        Anthropic[Anthropic API<br/>Claude AI]
    end

    UI -->|POST /api/query| FastAPI
    FastAPI --> RAGSystem
    RAGSystem --> SessionMgr
    RAGSystem --> AIGen
    AIGen -->|Tool Use| ToolMgr
    AIGen <-->|API Calls| Anthropic
    ToolMgr --> SearchTool
    SearchTool --> VectorStore
    VectorStore --> ChromaDB
    ChromaDB --> Collections
    Collections --> Catalog
    Collections --> Content
```

## Document Processing Flow

```mermaid
flowchart TD
    Start([Document Upload]) --> Read[Read Document<br/>document_processor.py]
    Read --> Parse[Parse Metadata<br/>Title, Instructor, Link]
    Parse --> Lessons[Extract Lessons<br/>Lesson markers]
    Lessons --> Chunk[Chunk Text<br/>800 chars, 100 overlap]
    Chunk --> Context[Add Context<br/>'Course X Lesson Y: ...']
    Context --> Embed[Generate Embeddings<br/>all-MiniLM-L6-v2]
    Embed --> Store1[Store Metadata<br/>course_catalog]
    Embed --> Store2[Store Content<br/>course_content]
    Store1 --> DB[(ChromaDB)]
    Store2 --> DB
    DB --> Ready([Ready for Search])

    style Start fill:#e1f5e1
    style Ready fill:#e1f5e1
    style DB fill:#fff4e1
    style Embed fill:#e1f0ff
```

## Query Processing Detail

```mermaid
flowchart TD
    Query[User Query:<br/>'What is MCP?'] --> PrepPrompt[Prepare Prompt<br/>+ System instructions<br/>+ Conversation history]
    PrepPrompt --> Claude1[Claude Call #1<br/>With tools available]
    Claude1 --> Decision{Claude<br/>Decision}

    Decision -->|Direct Answer| Return1[Return Answer]
    Decision -->|Use Tool| ToolCall[Tool Call:<br/>search_course_content]

    ToolCall --> ResolveCourse[Resolve Course Name<br/>'MCP' → Full title]
    ResolveCourse --> BuildFilter[Build Filter<br/>course + lesson]
    BuildFilter --> Embedding[Convert Query<br/>to Embedding]
    Embedding --> ChromaQuery[ChromaDB Query<br/>Cosine similarity]
    ChromaQuery --> TopK[Get Top 5 Chunks<br/>Most similar]
    TopK --> Format[Format Results<br/>+ Sources]

    Format --> Claude2[Claude Call #2<br/>With search results]
    Claude2 --> Return2[Generate Final Answer<br/>Based on context]

    Return1 --> Response[Response + Sources]
    Return2 --> Response
    Response --> SaveSession[Save to Session<br/>History]
    SaveSession --> End([Return to User])

    style Query fill:#e1f5e1
    style End fill:#e1f5e1
    style ChromaQuery fill:#e1f0ff
    style Claude1 fill:#ffe1e1
    style Claude2 fill:#ffe1e1
```

## Data Storage Structure

```mermaid
graph LR
    subgraph ChromaDB
        subgraph "course_catalog Collection"
            Meta1[Document: Course Title]
            Meta2[Metadata:<br/>- title<br/>- instructor<br/>- course_link<br/>- lessons JSON<br/>- lesson_count]
            Meta3[Embedding:<br/>Title vector]
        end

        subgraph "course_content Collection"
            Content1[Document: Chunk text]
            Content2[Metadata:<br/>- course_title<br/>- lesson_number<br/>- chunk_index]
            Content3[Embedding:<br/>Content vector]
        end
    end

    Doc[Course Document] -->|Process| Chunks[528 Chunks]
    Doc -->|Extract| MetaInfo[Course Metadata]

    MetaInfo --> Meta1
    MetaInfo --> Meta2
    Meta1 --> Meta3

    Chunks --> Content1
    Chunks --> Content2
    Content1 --> Content3

    style Doc fill:#e1f5e1
    style Meta3 fill:#e1f0ff
    style Content3 fill:#e1f0ff
```

## Session Management

```mermaid
stateDiagram-v2
    [*] --> NoSession: User visits site
    NoSession --> SessionCreated: First query
    SessionCreated --> Active: session_1 created

    Active --> Processing: User asks question
    Processing --> Searching: AI uses search tool
    Searching --> Generating: Results returned
    Generating --> Updated: Answer generated
    Updated --> Active: Session history updated

    Active --> Processing: Next question

    state Active {
        [*] --> Empty
        Empty --> HasHistory: Store Q&A
        HasHistory --> Trimmed: Max 4 messages (2 exchanges)
        Trimmed --> HasHistory: New Q&A
    }
```

## Component Interaction Map

```mermaid
mindmap
  root((RAG System))
    Frontend
      HTML Interface
      JavaScript Client
      Markdown Rendering
      Session Storage
    Backend API
      FastAPI Routes
      Request/Response Models
      CORS Middleware
      Static File Serving
    RAG Core
      Document Processor
        File Reading
        Metadata Extraction
        Text Chunking
        Lesson Parsing
      Vector Store
        ChromaDB Client
        Embedding Function
        Search Interface
        Course Resolution
      AI Generator
        Claude API Client
        Tool Execution
        Response Generation
        Context Management
      Session Manager
        Session Creation
        History Tracking
        Message Storage
        Context Formatting
    Tools
      Tool Manager
        Tool Registry
        Tool Execution
        Source Tracking
      Search Tool
        Query Processing
        Result Formatting
        Source Citation
    External
      Anthropic API
      ChromaDB Storage
      Sentence Transformers
```

## Key Metrics

| Metric | Value |
|--------|-------|
| **Processing Time** | 2-4 seconds |
| **Chunk Size** | 800 characters |
| **Chunk Overlap** | 100 characters |
| **Max Search Results** | 5 chunks |
| **Session History** | 2 exchanges (4 messages) |
| **Embedding Model** | all-MiniLM-L6-v2 |
| **Claude Model** | claude-sonnet-4-20250514 |
| **Total Courses** | 4 |
| **Total Chunks** | 528 |
| **Collections** | 2 (catalog + content) |

