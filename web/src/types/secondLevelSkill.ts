/** 工作区二级技能 metadata（与 GET /api/second-level-skills 列表项一致） */
export type SecondLevelSkillMeta = {
  id: string;
  name: string;
  description?: string;
  source_run_id?: string;
  created_at?: string;
  updated_at?: string;
};

export type SecondLevelSkillDetail = {
  metadata: SecondLevelSkillMeta;
  content: string;
};
