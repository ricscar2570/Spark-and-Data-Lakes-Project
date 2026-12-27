from orchestration.stedi import dag

if __name__ == "__main__":
    result = dag.test()
    assert result.state == "success"
    assert {t.task_id: t.state for t in result.get_task_instances()} == {
        "publish": "success", "validate": "success"}
    print("AIRFLOW PASS")
