import React, { useEffect, useState } from 'react';
import { BookOpen } from 'lucide-react';
import { apiFetch } from '../api/client';
import { useStoreInfo } from '../context/StoreContext';
import { useToast } from '../context/ToastContext';
import type { PublicStoreInfo } from '../types';

export function OurStorySettingsCard({
  form,
  onUpdated,
}: {
  form: PublicStoreInfo;
  onUpdated: (next: PublicStoreInfo) => void;
}) {
  const { refreshStoreInfo } = useStoreInfo();
  const { showToast } = useToast();

  const [heading, setHeading] = useState(form.our_story_heading || '');
  const [body, setBody] = useState(form.our_story_body || '');
  const [mission, setMission] = useState(form.our_story_mission || '');
  const [vision, setVision] = useState(form.our_story_vision || '');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setHeading(form.our_story_heading || '');
    setBody(form.our_story_body || '');
    setMission(form.our_story_mission || '');
    setVision(form.our_story_vision || '');
  }, [form.our_story_heading, form.our_story_body, form.our_story_mission, form.our_story_vision]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await apiFetch<PublicStoreInfo>('/api/v1/admin/settings', {
        method: 'PATCH',
        body: JSON.stringify({
          our_story_heading: heading.trim(),
          our_story_body: body.trim(),
          our_story_mission: mission.trim(),
          our_story_vision: vision.trim(),
        }),
      });
      onUpdated(updated);
      await refreshStoreInfo();
      showToast('Our Story content updated successfully.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to save Our Story.', 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={handleSave} className="card-surface space-y-4 p-6">
      <div className="flex items-center gap-2 text-[var(--brand-primary)]">
        <BookOpen className="h-5 w-5" aria-hidden="true" />
        <h2 className="text-xl font-bold text-[var(--text-primary)]">Our Story Page Content</h2>
      </div>
      <p className="text-xs text-[var(--text-muted)]">
        Customize the heading, brand story, mission, and vision displayed on <code>/about</code>.
        Leave any field blank to keep the default copy.
      </p>

      <div>
        <label htmlFor="story-heading" className="block text-xs font-semibold">
          Heading
        </label>
        <input
          id="story-heading"
          type="text"
          maxLength={200}
          placeholder="Made slowly. Chosen thoughtfully."
          value={heading}
          onChange={(e) => setHeading(e.target.value)}
          className="input-field mt-1"
        />
      </div>

      <div>
        <label htmlFor="story-body" className="block text-xs font-semibold">
          Brand Story (separate paragraphs with a blank line)
        </label>
        <textarea
          id="story-body"
          rows={5}
          maxLength={5000}
          placeholder="Write your handmade soap craft story here..."
          value={body}
          onChange={(e) => setBody(e.target.value)}
          className="input-field mt-1"
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="story-mission" className="block text-xs font-semibold">
            Our Mission
          </label>
          <textarea
            id="story-mission"
            rows={3}
            maxLength={2000}
            value={mission}
            onChange={(e) => setMission(e.target.value)}
            className="input-field mt-1"
          />
        </div>
        <div>
          <label htmlFor="story-vision" className="block text-xs font-semibold">
            Our Vision
          </label>
          <textarea
            id="story-vision"
            rows={3}
            maxLength={2000}
            value={vision}
            onChange={(e) => setVision(e.target.value)}
            className="input-field mt-1"
          />
        </div>
      </div>

      <button type="submit" disabled={saving} className="btn-primary text-xs">
        {saving ? 'Saving...' : 'Save Our Story'}
      </button>
    </form>
  );
}
