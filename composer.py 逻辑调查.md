### composer.py 逻辑调查

compose(
		question: str, 
		u: UOut,   //来自understand
		plan_res: PlanResult | None,   // plan_res, exec_results = self._plan_and_run(question, u_s)
		exec_results: list[ExecResult], *, index: TreeIndex, client=None) 
     -> ComposeResult:

