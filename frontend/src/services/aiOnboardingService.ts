import api from "./api";
import type {
  AiOnboardingApproveInput,
  AiOnboardingDraft,
} from "../types/aiOnboarding";

/**
 * Typed wrappers around the /ai/onboarding endpoints. Components should
 * call these (via the useAiOnboarding hooks) rather than hitting `api`
 * directly.
 */

export async function generateDraft(
  clientBusinessId: number
): Promise<AiOnboardingDraft> {
  const { data } = await api.post<AiOnboardingDraft>(
    "/ai/onboarding/generate",
    null,
    { params: { client_business_id: clientBusinessId } }
  );
  return data;
}

export async function listDrafts(
  clientBusinessId: number
): Promise<AiOnboardingDraft[]> {
  const { data } = await api.get<AiOnboardingDraft[]>(
    `/ai/onboarding/drafts/${clientBusinessId}`
  );
  return data;
}

export async function approveDraft(
  draftId: number,
  data: AiOnboardingApproveInput
): Promise<AiOnboardingDraft> {
  const { data: draft } = await api.post<AiOnboardingDraft>(
    `/ai/onboarding/drafts/${draftId}/approve`,
    data
  );
  return draft;
}

export async function applyDraft(draftId: number): Promise<AiOnboardingDraft> {
  const { data } = await api.post<AiOnboardingDraft>(
    `/ai/onboarding/drafts/${draftId}/apply`
  );
  return data;
}
