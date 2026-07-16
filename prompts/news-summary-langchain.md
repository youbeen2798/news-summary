[목표]
뉴스URL을 요약

[역할]
파이가 앱 개발하고, 요약은 써머가 담당, 체커는 팩트체커를 함

[맥락]
- 내 상황 : 팀장님이 뉴스요약을 지시해서 낼 오전까지 해야 함
- 독자 : 팀장님 (업무를 잘 모름)


[입력] 

[작업방법]
- 앱 개발
    - 워크플로우
        - 뉴스URL 묻기
        - 뉴스URL 요약 프롬프트 작성 : 프롬프트 작성 가이드 준용
        - 나에게 승인 요청
        - LLM에 요청
        - LLM 응답을 파싱
        - HTML로 생성 : results/{뉴스주제}_{YYYYMMDD}_{HHMM}.html

    - 기술요구사항
        - LLM : Groq LPU (openai/gpt-oss-120b)
        - API Key: `.env`
        - LangChain과 LangGraph 사용하여 개발
        - MemorySaver 사용하여 데이터 공유와 트랜잭션 분리
        - LCEL 체인 사용하고 비동기 스트리밍 처리
          - 프롬프트 조립 : ChatPromptTemplate 사용하고 시스템 메시지와 유저 메시지는 반드시 분리
          - Output Parser 대신에 Structured Output 방식 사용 : 응답 클래스 구조는 적절히 구성. 단, 출처와 원문 링크는 필수
        - streamlit으로 웹 챗봇으로 개발
    - 테스트 및 버그 수정
    - README 작성
        - 개요 : 목표 및 주요 기능
        - 실행방법 : 가상환경 설정 및 실행
        - Graph 구조를 Mermaid와 PlantUML 스크립트로 제작
        - 주요 소스설명

[출력]
- langchain/(소스, requirements.txt, README.md)

[제약조건]
- MUST
    - 추가 정보나 내 의사결정이 필요하면 반드시 나에게 요청
    - context7 mcp 사용
    - 시스템 메시지와 유저 메시지는 반드시 분리
- MUST NOT
    - 추측해서 작업하지 않고 팩트에 기반하여 작업
- 완료조건
    - 모든 출력물이 생성

[예시]

