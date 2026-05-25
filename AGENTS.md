# 배포용 Codex 실행 지침

이 폴더는 `research_idea_tool`의 배포용 한국어 가이드 폴더이다. 사용자가 이
폴더에서 Codex를 열고 “현재 폴더에서 진행해줘”라고 요청하면, 현재 폴더를
tool root로 보고 작업한다.

## Root

이 파일이 있는 폴더가 `distribution_ko`이면, 실제 실행 root는 현재 폴더이다.

```text
.
```

실행 스크립트:

- `tools/idea_factory.py`
- `tools/validate_idea_run.py`
- `tools/literature_survey.py`
- `tools/paper_structure.py`
- `tools/idea_combiner.py`
- `tools/ensure_utf8_bom.py`
- `tools/check_setup.py`

## 기본 행동

사용자가 “현재 폴더에서 진행해줘”라고 하면 다음을 수행한다.

1. `README.md`와 `API_REQUIREMENTS.md`를 확인한다.
2. `python tools\check_setup.py`로 배포 폴더 상태를 점검한다.
3. 현재 폴더에서 context 파일을 찾는다.
4. context 파일이 없으면 사용자에게 요청한다.
5. API 환경변수와 SCImago CSV 존재 여부를 확인한다.
6. 필요한 config가 없으면 `templates/`를 참고해 현재 폴더에 config를 만든다.
7. `idea_factory.py`, `validate_idea_run.py`, `literature_survey.py`,
   `paper_structure.py`, `idea_combiner.py`를 순서대로 실행한다.
8. 사용자가 읽을 Markdown 산출물은 한국어 `.ko.md` companion도 만든다.
9. 한국어 `.ko.md` 파일은 `ensure_utf8_bom.py`로 UTF-8 BOM 정규화한다.
10. 최종 답변에는 주요 산출물 링크와 formal G1 novelty 필요성을 포함한다.

## 질문만 원하는 경우

사용자가 새 주제에 대해 “파일 생성 없이 먼저 상담”을 원하면 pipeline을 바로
실행하지 않는다. 먼저 다음을 평가한다.

- 현재 연구와의 연결
- baseline 가능성
- control 가능성
- novelty risk
- survey 필요 여부
- full pipeline 실행 가치

## 경계

현재 배포 폴더 내부에만 파일을 쓴다. main research pipeline 폴더에는 쓰지
않는다.

## 사용자용 한국어 파일

사용자가 직접 읽는 `.md` 산출물은 항상 `.ko.md`도 생성한다.

예:

- `reading_guide.ko.md`
- `curated_literature_combination_brief.ko.md`
- `paper_enrichment_top10.ko.md`
- `combination_summary.ko.md`

JSON, JSONL, CSV, schema의 key는 번역하지 않는다.
