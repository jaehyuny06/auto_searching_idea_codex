# API 및 외부 데이터 준비 안내

이 문서는 `research_idea_tool`을 처음 사용하는 사람이 어떤 API와 외부 데이터를
준비해야 하는지 설명한다. 실제 API key는 이 파일에 적지 않는다. API key와
이메일은 환경변수로만 설정한다.

## 요약

필수에 가까운 준비물:

- Semantic Scholar API key
- 연락용 이메일
- SCImago journal ranking CSV

선택 준비물:

- OpenAlex API key
- Clarivate / Journal Citation Reports 데이터 또는 API

API key 없이도 일부 기능은 실행할 수 있지만, 제대로 된 문헌 수집과 50편 이상
survey를 하려면 Semantic Scholar API key를 준비하는 것이 좋다.

## 1. Semantic Scholar API

### 용도

Semantic Scholar API는 이 툴의 핵심 문헌 수집원이다.

사용되는 기능:

- keyword 기반 논문 검색
- DOI 또는 paperId 기반 논문 metadata 조회
- abstract, venue, citation count, authors, publication type 수집
- references 추적
- 관련 논문 후보 수집

### 필요한 값

환경변수 이름:

```powershell
$env:SEMANTIC_SCHOLAR_API_KEY="여기에_본인_key"
```

### rate limit

Semantic Scholar는 key별 rate limit이 있을 수 있다. 현재 수집기는 기본적으로
1초에 1회 정도로 요청을 제한하도록 설계되어 있다.

### 없으면 어떻게 되는가

API key가 없으면 공개 호출로 일부 검색이 될 수 있지만, 429 rate limit에 걸릴
가능성이 크다. 새 프로젝트에서 본격적으로 survey를 하려면 key를 준비하는 것을
권장한다.

## 2. 연락용 이메일

### 용도

Crossref, OpenAlex 등 scholarly API는 요청자를 식별할 수 있는 이메일을 함께
보내는 것을 권장한다.

환경변수 이름:

```powershell
$env:CONTACT_EMAIL="your_email@example.edu"
```

### 어디에 쓰이는가

- Crossref polite request
- OpenAlex polite request 또는 계정 식별
- API 로그에서 책임 있는 사용자를 표시

## 3. Crossref API

### 용도

Crossref는 DOI 기반 metadata 보강에 사용된다.

사용되는 정보:

- DOI metadata
- journal/container title
- publisher
- publication year
- publication type

### API key 필요 여부

일반적으로 key 없이 사용할 수 있다. 대신 연락용 이메일을 설정하는 것이 좋다.

### 필요한 환경변수

Crossref 전용 key는 필요하지 않고, 아래 이메일만 설정하면 된다.

```powershell
$env:CONTACT_EMAIL="your_email@example.edu"
```

## 4. arXiv API

### 용도

arXiv는 preprint와 최신 논문 후보를 보강하는 데 사용된다.

### API key 필요 여부

필요하지 않다.

### 주의

arXiv는 연속 요청을 느리게 보내야 한다. 수집기는 arXiv 요청 사이에 충분한
간격을 두도록 설계되어 있다.

## 5. SCImago CSV

### 용도

SCImago CSV는 Q1/SJR journal filtering에 사용된다.

이 툴은 논문 자체를 SCImago에서 검색하는 것이 아니라, Semantic Scholar 등에서
수집한 논문의 journal/venue를 SCImago CSV와 매칭해서 `Q1`, `SJR` 정보를 붙인다.

### 필요한 파일

예:

```text
distribution_ko\data\scimago.csv
```

config에서는 다음처럼 지정한다.

```json
"scimago_csv": "data/scimago.csv",
"require_q1": true
```

### 분야를 넓게 잡아도 되는가

초기 Stage 0에서는 넓게 잡아도 된다. 예를 들어 `Physics and Astronomy` 전체를
쓰면 관련 없는 저널도 포함되지만, 실제 필터는 검색된 논문의 journal에 대해서만
적용된다. 관련성은 `required_keywords`, `topic_terms`, 그리고 사람이 읽는
screening 과정에서 조정한다.

## 6. OpenAlex API

### 용도

OpenAlex는 Semantic Scholar와 Crossref의 보조 데이터원으로 쓸 수 있다.

가능한 활용:

- venue/source 보강
- concept/topic 보강
- citation graph 보강
- Semantic Scholar 누락 논문 보강

### 현재 필수인가

필수는 아니다. 현재 기본 pipeline은 Semantic Scholar, Crossref, arXiv, SCImago
CSV 중심으로 동작한다.

## 7. Clarivate / Journal Citation Reports

### 용도

공식 Impact Factor와 JCR quartile을 엄밀하게 쓰려면 Clarivate 또는 Journal
Citation Reports 데이터가 필요하다.

### 현재 필수인가

필수는 아니다. 보통은 기관 구독이나 라이선스가 필요하다.

대안:

- SCImago Q1/SJR
- citation count
- journal/venue relevance
- 사람이 직접 screening

## 환경변수 설정 예시

PowerShell에서:

```powershell
cd path\to\distribution_ko
$env:SEMANTIC_SCHOLAR_API_KEY="여기에_본인_S2_API_KEY"
$env:CONTACT_EMAIL="your_email@example.edu"
```

환경변수는 현재 터미널 세션에서만 유지된다. 새 터미널을 열면 다시 설정해야 한다.

## API key를 파일에 저장하지 말 것

하지 말아야 할 것:

```text
README.md에 key 적기
config JSON에 key 적기
Git 저장소에 .env 업로드하기
채팅이나 문서에 key 반복 노출하기
```

권장:

```powershell
$env:SEMANTIC_SCHOLAR_API_KEY="..."
$env:CONTACT_EMAIL="..."
```

## API 얻는 방법

### Semantic Scholar API key

1. Semantic Scholar API 문서 페이지에 접속한다.
2. API key 발급 또는 request access 항목을 찾는다.
3. 본인 이메일과 용도를 입력한다.
4. 발급된 key를 복사한다.
5. key를 파일에 저장하지 말고, 실행할 터미널에서 환경변수로 설정한다.

공식 문서:

```text
https://api.semanticscholar.org/api-docs/
```

### SCImago CSV

1. SCImago Journal & Country Rank 사이트에 접속한다.
2. Subject Area 또는 Category를 선택한다.
3. 연도와 분야를 정한다.
4. journal ranking 결과를 CSV로 내려받는다.
5. CSV를 이 배포 폴더의 `data/scimago.csv`로 둔다.
6. survey config의 `scimago_csv`에 `data/scimago.csv`를 적는다.

사이트:

```text
https://www.scimagojr.com/
```

### OpenAlex API key

1. OpenAlex developer 문서에 접속한다.
2. 계정 또는 API key 발급 절차를 따른다.
3. key를 파일에 저장하지 않고 환경변수로 관리한다.

공식 문서:

```text
https://docs.openalex.org/
```

### Clarivate / JCR 데이터

1. 학교 또는 기관 도서관이 Web of Science / Journal Citation Reports를
   구독하는지 확인한다.
2. 가능하면 JCR journal list를 CSV로 export한다.
3. Clarivate API 접근 권한이 있다면 기관 계정 관리자에게 API 사용 가능 여부를
   확인한다.

주의:

- Clarivate/JCR 데이터는 라이선스 제한이 있을 수 있다.
- 공개 배포용 폴더에 원본 JCR 데이터를 포함하지 않는다.
