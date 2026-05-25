# Research Idea Tool 사용 가이드

이 문서는 `research_idea_tool`을 처음 사용하는 사람이 새 연구 주제에 대해
문헌 조사, gap mapping, 후보 아이디어 생성을 반복적으로 수행할 수 있도록 만든
한국어 가이드이다.

목표는 다음이다.

- 현재 연구 결과를 정리한다.
- 핵심 문헌과 관련 문헌을 수집한다.
- Q1/SJR 등으로 1차 필터링한다.
- 논문별 mechanism, baseline, control, metric, limitation을 구조화한다.
- 현재 연구 gap과 문헌 아이디어를 결합해 Stage 0 후보를 만든다.
- 사용자가 읽는 문서는 한국어 companion 파일도 함께 만든다.

중요:

이 툴이 만드는 결과는 모두 Stage 0 candidate이다. novelty를 증명하지 않고,
논문 claim을 확정하지 않는다. 실제 연구 가설로 승격하려면 formal G1 novelty
검증이 필요하다.

## 폴더 구조

이 배포용 폴더는 독립 실행형으로 배포할 수 있게 구성되어 있다.

예:

```text
distribution_ko/
  README.md
  API_REQUIREMENTS.md
  AGENTS.md
  requirements.txt
  run_pipeline.ps1
  tools/
    idea_factory.py
    validate_idea_run.py
    literature_survey.py
    paper_structure.py
    idea_combiner.py
    ensure_utf8_bom.py
    check_setup.py
  templates/
  prompts/
  schemas/
  data/
  examples/
```

터미널에서 실행할 때는 이 배포 폴더로 이동한다.

```powershell
cd path\to\distribution_ko
```

이 도구는 Python 표준 라이브러리만 사용한다. 별도 `pip install`은 필요하지
않다. 권장 버전은 Python 3.10 이상이다.

## 처음 사용하는 사람이 준비할 것

최소 준비물:

1. 현재 연구 내용을 정리한 Markdown 파일
2. Semantic Scholar API key
3. 연락용 이메일
4. `data/scimago.csv` 위치에 둔 SCImago CSV
5. 연구 주제에 맞는 seed query 3-10개

API와 외부 데이터 준비 방법은 다음 파일을 참고한다.

```text
distribution_ko/API_REQUIREMENTS.md
```

준비 상태는 다음 명령으로 점검한다.

```powershell
python tools\check_setup.py
```

## 가장 쉬운 사용법

새 세션이나 새 터미널에서 Codex를 열고, 이 배포 폴더 안에서 다음처럼 요청한다.

```text
현재 폴더에서 진행해줘.
```

그러면 Codex는 다음을 확인해야 한다.

- 현재 연구 context 파일이 있는가?
- API 환경변수가 설정되어 있는가?
- SCImago CSV가 있는가?
- 새 프로젝트용 config가 있는가?
- 없으면 어떤 파일을 새로 만들어야 하는가?

이 요청만으로 진행되게 하려면, 아래 파일 중 하나를 미리 준비해두는 것이 좋다.

```text
current_research_context.md
```

또는 템플릿을 복사해 새 이름으로 만든다.

```text
distribution_ko/templates/current_research_context.template.md
```

## 전체 pipeline 개요

이 툴의 기본 흐름은 다음과 같다.

```text
1. 현재 연구 context 정리
2. idea_factory.py
   -> 현재 연구 내부의 gap과 후보 아이디어 생성
3. literature_survey.py
   -> Semantic Scholar / Crossref / arXiv / SCImago 기반 문헌 수집
4. paper_structure.py
   -> 논문별 mechanism / baseline / control / metric / limitation 구조화
5. Codex 또는 LLM enrichment
   -> 상위 논문을 더 의미 있게 해석
6. idea_combiner.py
   -> 현재 연구 gap과 문헌 fragment를 결합
7. 한국어 사용자 문서 생성
8. formal G1 novelty 검증 전까지 Stage 0 candidate로 유지
```

## Step 1. 현재 연구 context 작성

가장 중요한 입력은 현재 연구 context이다.

예시 파일:

```text
my_research_context.md
```

권장 구조:

```markdown
# Current Research Context

## 연구 주제

...

## 현재까지 확인한 결과

...

## 테스트 중인 방향

...

## 실패했거나 기각한 방향

...

## 사용한 모델 / 시스템

...

## 주요 metric

...

## baseline

...

## control

...

## 아직 불안한 한계

...

## 피하고 싶은 방향

...

## 핵심 seed 논문 또는 키워드

...
```

작성 팁:

- 성공한 결과만 쓰지 말고 실패한 결과도 쓴다.
- baseline과 control을 구체적으로 쓴다.
- “이 부분이 찜찜하다”는 한계를 반드시 쓴다.
- novelty를 주장하지 말고, 현재 상태를 있는 그대로 쓴다.

## Step 2. API 환경변수 설정

PowerShell에서:

```powershell
cd path\to\distribution_ko
$env:SEMANTIC_SCHOLAR_API_KEY="본인_S2_API_KEY"
$env:CONTACT_EMAIL="your_email@example.edu"
```

API key는 config나 README에 적지 않는다.

## Step 3. idea config 만들기

템플릿:

```text
distribution_ko/templates/idea_config.template.json
```

복사해서 새 파일을 만든다.

예:

```text
idea_config.my_project.json
```

수정할 핵심 항목:

- `run_id`
- `topic_hint`
- `output_dir`
- `context_files`
- `focus_axes`
- `forbidden_directions`

실행:

```powershell
python tools\idea_factory.py idea_config.my_project.json
python tools\validate_idea_run.py runs\my_project
```

주요 출력:

```text
runs/my_project/research_context_digest.md
runs/my_project/gap_map.md
runs/my_project/hypothesis_candidates.md
runs/my_project/validation_report.md
```

사용자가 읽을 문서는 `.ko.md`도 함께 만든다.

## Step 4. 문헌 survey config 만들기

템플릿:

```text
distribution_ko/templates/literature_survey_config.template.json
```

복사해서 새 파일을 만든다.

예:

```text
literature_survey_config.my_project.json
```

수정할 핵심 항목:

- `survey_id`
- `topic`
- `output_dir`
- `seed_queries`
- `required_keywords`
- `scimago_csv`
- `require_q1`

실행:

```powershell
python tools\literature_survey.py literature_survey_config.my_project.json
```

주요 출력:

```text
literature_survey_automation/runs/my_project_survey/survey_papers.csv
literature_survey_automation/runs/my_project_survey/survey_papers.jsonl
literature_survey_automation/runs/my_project_survey/screening_summary.md
literature_survey_automation/runs/my_project_survey/gap_clues.md
```

`survey_papers.csv`는 Excel에서 열어 50편 후보를 검토하는 용도이다.

## Step 5. 논문 구조화

템플릿:

```text
distribution_ko/templates/paper_structure_config.template.json
```

복사해서 새 파일을 만든다.

예:

```text
paper_structure_config.my_project.json
```

실행:

```powershell
python tools\paper_structure.py paper_structure_config.my_project.json
```

주요 출력:

```text
paper_structure_automation/runs/my_project_survey/paper_idea_matrix.csv
paper_structure_automation/runs/my_project_survey/paper_idea_fragments.jsonl
paper_structure_automation/runs/my_project_survey/gap_evidence.jsonl
paper_structure_automation/runs/my_project_survey/paper_structure_summary.md
```

주의:

`paper_structure.py`는 title/abstract 기반 1차 구조화이다. close reading을
대체하지 않는다.

## Step 6. 상위 논문 enrichment

상위 5-10편은 Codex 또는 LLM으로 더 자세히 구조화하는 것이 좋다.

참고 prompt:

```text
prompts/paper_enrichment.md
```

출력 schema:

```text
schemas/paper_enrichment.schema.json
```

권장 출력 파일:

```text
paper_enrichment_automation/runs/my_project_top10/paper_enrichment_top10.jsonl
paper_enrichment_automation/runs/my_project_top10/paper_enrichment_top10.ko.md
```

enrichment에서 반드시 포함할 항목:

- core contribution
- reusable mechanism
- baseline or comparator
- candidate controls
- metrics
- limitations
- combination hooks
- novelty risks
- feasibility risks
- evidence snippets

## Step 7. 아이디어 조합

템플릿:

```text
distribution_ko/templates/idea_combiner_config.template.json
```

복사해서 새 파일을 만든다.

예:

```text
idea_combiner_config.my_project.json
```

실행:

```powershell
python tools\idea_combiner.py idea_combiner_config.my_project.json
```

주요 출력:

```text
idea_combination_automation/runs/my_project_combination/combination_candidates.md
idea_combination_automation/runs/my_project_combination/combination_candidates.jsonl
idea_combination_automation/runs/my_project_combination/combination_summary.md
```

사용자가 읽을 요약은 한국어 companion 파일도 만든다.

```text
combination_summary.ko.md
```

## Step 8. 한국어 사용자 문서 만들기

사용자가 직접 읽는 Markdown 문서는 항상 한국어 companion 파일을 만든다.

예:

```text
curated_literature_combination_brief.md
curated_literature_combination_brief.ko.md

enrichment_summary.md
enrichment_summary.ko.md

combination_summary.md
combination_summary.ko.md
```

한국어 파일은 UTF-8 BOM으로 저장한다.

```powershell
python tools\ensure_utf8_bom.py path\to\file.ko.md
```

여러 파일을 한 번에 처리할 수도 있다.

```powershell
python tools\ensure_utf8_bom.py file1.ko.md file2.ko.md file3.ko.md
```

## Step 9. 결과 읽는 순서

처음 보는 사용자는 다음 순서로 읽는다.

1. `reading_guide.ko.md`
2. `curated_literature_combination_brief.ko.md`
3. `paper_enrichment_top10.ko.md`
4. `survey_papers.csv`
5. `paper_idea_matrix.csv`
6. `combination_candidates.md`

자동 조합 결과는 넓게 생성되므로 그대로 채택하지 않는다. 사람이 curated brief와
비교하면서 후보를 고른다.

## 새 주제에 대해 질문만 하고 싶을 때

항상 full pipeline을 돌릴 필요는 없다. 새 주제가 떠올랐고 “이게 연구 아이디어가
될 수 있을까?” 정도를 묻고 싶다면 다음 형식으로 Codex에게 질문한다.

```text
새 주제 아이디어 상담을 하고 싶어.
주제: ...
내 현재 결과와의 연결: ...
관련 있어 보이는 문헌/키워드: ...
내가 궁금한 점: ...
피하고 싶은 방향: ...

아직 파일 생성은 하지 말고, 어떤 추가 정보가 필요한지와
Stage 0 후보로 볼 수 있는지 먼저 평가해줘.
```

이 경우 Codex는 파일을 만들기 전에 다음을 확인해야 한다.

- 이 주제가 현재 연구 context와 어떻게 연결되는가?
- baseline/control이 떠오르는가?
- novelty risk가 너무 큰가?
- literature survey가 필요한가?
- full pipeline을 돌릴 가치가 있는가?

## 새 주제로 full pipeline을 돌리고 싶을 때

Codex에게 다음처럼 요청한다.

```text
새 연구 주제로 Stage 0 idea generation을 진행해줘.
현재 폴더에서 진행하고, 필요한 config를 만들어줘.
사용자용 문서는 한국어 .ko.md도 함께 만들어줘.
```

그리고 context 파일을 제공한다.

```text
my_new_research_context.md
```

Codex는 다음을 해야 한다.

1. context 파일 확인
2. API 환경변수 확인
3. SCImago CSV 확인
4. config 생성
5. `idea_factory.py` 실행
6. `validate_idea_run.py` 실행
7. `literature_survey.py` 실행
8. `paper_structure.py` 실행
9. 필요하면 top paper enrichment 수행
10. `idea_combiner.py` 실행
11. 한국어 `.ko.md` 사용자 문서 생성
12. UTF-8 BOM 정규화
13. 최종적으로 “모든 후보는 formal G1 novelty 필요”라고 명시

## Codex에게 “현재 폴더에서 진행해줘”라고 했을 때 기대 동작

Codex는 다음 순서로 판단해야 한다.

1. `AGENTS.md`와 이 README를 읽는다.
2. 현재 폴더가 `distribution_ko`라면 현재 폴더를 tool root로 인식한다.
3. context 파일이 있는지 찾는다.
4. context 파일이 없으면 사용자에게 요청한다.
5. API 환경변수와 SCImago CSV를 확인한다.
6. config가 없으면 템플릿으로 만든다.
7. `python tools\check_setup.py`로 준비 상태를 점검한다.
8. pipeline을 실행한다.
9. 사용자용 한국어 문서를 만든다.
10. UTF-8 BOM을 적용한다.
11. 최종 답변에서 주요 산출물 링크를 제공한다.

## 자주 생기는 문제

### Semantic Scholar 429 오류

원인:

- API key가 없거나
- rate limit에 걸렸거나
- 너무 많은 요청을 빠르게 보낸 경우

해결:

- `SEMANTIC_SCHOLAR_API_KEY` 환경변수를 확인한다.
- 잠시 기다린 뒤 다시 실행한다.
- `per_query_limit`, `reference_seed_limit`, `references_per_seed`를 줄인다.

### 한국어가 깨져 보임

원인:

- Windows 콘솔 코드페이지 문제
- BOM 없는 UTF-8 파일을 일부 편집기에서 잘못 연 경우

해결:

```powershell
python tools\ensure_utf8_bom.py path\to\file.ko.md
```

PowerShell 출력이 깨져도 파일 자체가 UTF-8이면 실제 Markdown 편집기에서는
정상일 수 있다.

### Q1이 너무 많이 또는 너무 적게 잡힘

원인:

- SCImago subject area가 너무 넓거나 좁음
- journal title 매칭이 안 됨
- 분야가 여러 subject area에 걸쳐 있음

해결:

- 넓은 분야 CSV를 먼저 사용한다.
- 필요하면 관련 subject area CSV를 추가로 준비한다.
- Q1 필터는 품질 필터이고, 관련성 필터는 `required_keywords`,
  `topic_terms`, 사람의 screening으로 보완한다.

### 자동 조합 후보가 이상함

원인:

- heuristic fragment가 넓게 잡힘
- abstract만으로 논문 핵심을 잘못 추출함
- current context가 너무 길거나 구조가 불명확함

해결:

- 상위 5-10편에 대해 Codex/LLM enrichment를 수행한다.
- curated brief를 별도로 작성한다.
- 후보를 그대로 채택하지 말고 formal G1 novelty 전에 사람이 고른다.

## 산출물 해석 원칙

하지 말아야 할 것:

- Stage 0 후보를 novelty로 주장하기
- 자동 조합 결과를 그대로 hypothesis로 등록하기
- Q1 필터를 novelty 근거로 사용하기
- edge/topology claim을 LDOS, boundary, group velocity control 없이 주장하기

해야 할 것:

- baseline을 명시한다.
- control을 명시한다.
- expected failure mode를 쓴다.
- novelty risk를 쓴다.
- feasibility risk를 쓴다.
- formal G1 novelty 필요성을 명시한다.

## 최소 명령어 요약

```powershell
cd path\to\distribution_ko
$env:SEMANTIC_SCHOLAR_API_KEY="본인_S2_API_KEY"
$env:CONTACT_EMAIL="your_email@example.edu"

python tools\check_setup.py
python tools\idea_factory.py idea_config.my_project.json
python tools\validate_idea_run.py runs\my_project
python tools\literature_survey.py literature_survey_config.my_project.json
python tools\paper_structure.py paper_structure_config.my_project.json
python tools\idea_combiner.py idea_combiner_config.my_project.json
```

프로젝트 id와 config 파일 이름을 맞춰 두었다면 다음처럼 한 번에 실행할 수도 있다.

```powershell
.\run_pipeline.ps1 -ProjectId my_project
```

한국어 파일 인코딩 정규화:

```powershell
python tools\ensure_utf8_bom.py runs\my_project\reading_guide.ko.md
```

## 마지막 확인

최종 완료 조건:

- 필수 산출물이 생성됨
- JSONL 파일이 parse 가능함
- 사용자용 `.ko.md` 파일이 생성됨
- 한국어 파일이 UTF-8 BOM으로 저장됨
- claim-ready, proven, significant 같은 금지 표현이 없음
- 최종 답변에 “formal G1 novelty 필요”가 명시됨
