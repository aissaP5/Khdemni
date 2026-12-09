from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class HealthResponse(BaseModel):
    status: str
    provider: str
    api_key_configured: bool
    model_name: str
    version: str

class ExtractedProfileInfo(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    current_role: Optional[str] = None
    education: Optional[str] = None
    experience_years: Optional[float] = None
    languages: Optional[str] = None
    professional_summary: Optional[str] = None

class ExtractCVResponse(BaseModel):
    success: bool
    raw_text: str
    word_count: int
    char_count: int
    file_type: str
    message: Optional[str] = None
    extracted_profile: Optional[ExtractedProfileInfo] = None

class SkillTaxonomyItem(BaseModel):
    name: str
    category: Optional[str] = "technical"
    synonyms: List[str] = Field(default_factory=list)

class ExtractSkillsRequest(BaseModel):
    text: str
    known_skills: Optional[List[SkillTaxonomyItem]] = None

class ExtractedSkillItem(BaseModel):
    skill_name: str
    category: str
    confidence: float
    matched_text: str

class ExtractSkillsResponse(BaseModel):
    detected_skills: List[ExtractedSkillItem]
    total_found: int

class SemanticSimilarityRequest(BaseModel):
    text_a: str
    text_b: str

class SemanticSimilarityResponse(BaseModel):
    similarity: float
    normalized_percentage: float

class CandidateBatchItem(BaseModel):
    candidate_id: int
    summary_text: str
    skills: List[str]

class BatchSimilarityRequest(BaseModel):
    job_id: int
    job_profile_text: str
    candidates: List[CandidateBatchItem]

class BatchSimilarityResultItem(BaseModel):
    candidate_id: int
    similarity: float
    normalized_percentage: float

class BatchSimilarityResponse(BaseModel):
    job_id: int
    results: List[BatchSimilarityResultItem]

class SkillRequirementItem(BaseModel):
    name: str
    is_required: bool = True
    weight: float = 1.0
    expected_level: int = 3
    synonyms: List[str] = Field(default_factory=list)

class CandidateSkillItem(BaseModel):
    name: str
    level: int = 3
    experience_years: float = 1.0

class MatchWeights(BaseModel):
    skill_weight: float = 0.70
    semantic_weight: float = 0.20
    experience_weight: float = 0.10

class MatchExplainRequest(BaseModel):
    job_title: str
    job_description: str
    required_experience_years: float = 2.0
    skills_requirements: List[SkillRequirementItem]
    candidate_id: int
    candidate_reference: str
    candidate_summary: str
    candidate_experience_years: float = 0.0
    candidate_skills: List[CandidateSkillItem]
    weights: Optional[MatchWeights] = None

class SkillMatchDetail(BaseModel):
    skill_name: str
    status: str  # "matching", "related", "missing"
    is_required: bool
    importance_weight: float
    candidate_level: Optional[int] = None
    expected_level: int
    similarity_score: float
    notes: str

class MatchExplainResponse(BaseModel):
    candidate_id: int
    overall_score: float
    skill_score: float
    semantic_score: float
    experience_score: float
    matching_skills: List[str]
    related_skills: List[str]
    missing_required_skills: List[str]
    missing_preferred_skills: List[str]
    skill_details: List[SkillMatchDetail]
    factual_summary: str
    hr_verification_notes: List[str]
    weights_applied: Dict[str, float]
    algorithm_version: str = "khdemni-v1-hybrid"
