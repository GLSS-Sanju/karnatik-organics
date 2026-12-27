import React, { useEffect, useState } from 'react';
import { BookOpen, Edit3, Leaf, Package, Plus, Trash2 } from 'lucide-react';
import { apiFetch } from '../api/client';
import { SEOHead } from '../components/SEOHead';
import { useStoreInfo } from '../context/StoreContext';
import { useToast } from '../context/ToastContext';
import type {
  IngredientEntry,
  ProductIngredientItem,
  ProductSummary,
  StorySection,
} from '../types';
import { AdminLayout } from './AdminLayout';

const EMPTY_ING_FORM = {
  title: '',
  subtitle: '',
  description: '',
  benefits: '',
  product_id: '',
  display_order: 0,
  is_active: true,
};

const EMPTY_STORY_SEC_FORM = {
  title: '',
  tag: '',
  body: '',
  display_order: 0,
  is_active: true,
};

export function AdminContentPage() {
  const { refreshStoreInfo } = useStoreInfo();
  const { showToast } = useToast();

  // Existing Product Ingredients (Edit Old)
  const [prodIngredients, setProdIngredients] = useState<ProductIngredientItem[]>([]);
  const [editingProdId, setEditingProdId] = useState<string | null>(null);
  const [prodForm, setProdForm] = useState({
    ingredients: '',
    benefits: '',
    weight_grams: 100,
    is_placeholder_data: false,
  });
  const [savingProd, setSavingProd] = useState(false);

  // New / Custom Ingredient Highlights CRUD
  const [items, setItems] = useState<IngredientEntry[]>([]);
  const [products, setProducts] = useState<ProductSummary[]>([]);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState(EMPTY_ING_FORM);
  const [savingIng, setSavingIng] = useState(false);

  // Main Our Story (Pre-filled with Existing Default Copy)
  const [storyHeading, setStoryHeading] = useState('');
  const [storyBody, setStoryBody] = useState('');
  const [storyMission, setStoryMission] = useState('');
  const [storyVision, setStoryVision] = useState('');
  const [savingStory, setSavingStory] = useState(false);

  // Additional Story Sections CRUD (Add New / Edit / Delete)
  const [storySections, setStorySections] = useState<StorySection[]>([]);
  const [editingStorySecId, setEditingStorySecId] = useState<string | null>(null);
  const [storySecForm, setStorySecForm] = useState(EMPTY_STORY_SEC_FORM);
  const [savingStorySec, setSavingStorySec] = useState(false);

  const loadAll = async () => {
    const [oldRows, ingRows, prodRows, story, secRows] = await Promise.all([
      apiFetch<ProductIngredientItem[]>('/api/v1/admin/content/product-ingredients').catch(() => []),
      apiFetch<IngredientEntry[]>('/api/v1/admin/ingredients').catch(() => []),
      apiFetch<ProductSummary[]>('/api/v1/products').catch(() => []),
      apiFetch<{
        our_story_heading: string;
        our_story_body: string;
        our_story_mission: string;
        our_story_vision: string;
      }>('/api/v1/admin/our-story').catch(() => null),
      apiFetch<StorySection[]>('/api/v1/admin/story-sections').catch(() => []),
    ]);
    setProdIngredients(Array.isArray(oldRows) ? oldRows : []);
    setItems(Array.isArray(ingRows) ? ingRows : []);
    setProducts(Array.isArray(prodRows) ? prodRows : []);
    setStorySections(Array.isArray(secRows) ? secRows : []);
    if (story) {
      setStoryHeading(story.our_story_heading || '');
      setStoryBody(story.our_story_body || '');
      setStoryMission(story.our_story_mission || '');
      setStoryVision(story.our_story_vision || '');
    }
  };

  useEffect(() => {
    void loadAll();
  }, []);

  // --- Handlers: Old Product Ingredients ---
  const startEditProduct = (p: ProductIngredientItem) => {
    setEditingProdId(p.id);
    setProdForm({
      ingredients: p.ingredients || '',
      benefits: p.benefits || '',
      weight_grams: p.weight_grams || 100,
      is_placeholder_data: false,
    });
  };

  const handleSaveProductIngredient = async (e: React.FormEvent, id: string) => {
    e.preventDefault();
    setSavingProd(true);
    try {
      await apiFetch(`/api/v1/admin/content/product-ingredients/${id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          ingredients: prodForm.ingredients.trim(),
          benefits: prodForm.benefits.trim(),
          weight_grams: Number(prodForm.weight_grams) || 100,
          is_placeholder_data: prodForm.is_placeholder_data,
        }),
      });
      setEditingProdId(null);
      await loadAll();
      showToast('Existing product ingredients updated live.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to update product ingredients.', 'error');
    } finally {
      setSavingProd(false);
    }
  };

  // --- Handlers: New Ingredient Highlights ---
  const resetForm = () => {
    setEditingId(null);
    setForm(EMPTY_ING_FORM);
  };

  const startEdit = (entry: IngredientEntry) => {
    setEditingId(entry.id);
    setForm({
      title: entry.title,
      subtitle: entry.subtitle || '',
      description: entry.description,
      benefits: entry.benefits || '',
      product_id: entry.product_id || '',
      display_order: entry.display_order,
      is_active: entry.is_active,
    });
  };

  const handleSaveIngredient = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingIng(true);
    try {
      const payload = {
        title: form.title.trim(),
        subtitle: form.subtitle.trim() || null,
        description: form.description.trim(),
        benefits: form.benefits.trim() || null,
        product_id: form.product_id || null,
        display_order: Number(form.display_order) || 0,
        is_active: form.is_active,
      };
      if (editingId) {
        await apiFetch<IngredientEntry>(`/api/v1/admin/ingredients/${editingId}`, {
          method: 'PATCH',
          body: JSON.stringify(payload),
        });
        showToast('Ingredient updated.', 'success');
      } else {
        await apiFetch<IngredientEntry>('/api/v1/admin/ingredients', {
          method: 'POST',
          body: JSON.stringify(payload),
        });
        showToast('Ingredient added.', 'success');
      }
      resetForm();
      await loadAll();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to save ingredient.', 'error');
    } finally {
      setSavingIng(false);
    }
  };

  const handleDeleteIngredient = async (id: string) => {
    try {
      await apiFetch(`/api/v1/admin/ingredients/${id}`, { method: 'DELETE' });
      if (editingId === id) resetForm();
      await loadAll();
      showToast('Ingredient deleted.', 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to delete ingredient.', 'error');
    }
  };

  // --- Handlers: Main Our Story ---
  const handleSaveStory = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingStory(true);
    try {
      await apiFetch('/api/v1/admin/our-story', {
        method: 'PATCH',
        body: JSON.stringify({
          our_story_heading: storyHeading.trim(),
          our_story_body: storyBody.trim(),
          our_story_mission: storyMission.trim(),
          our_story_vision: storyVision.trim(),
        }),
      });
      await refreshStoreInfo();
      showToast('Main Our Story updated live.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to save Our Story.', 'error');
    } finally {
      setSavingStory(false);
    }
  };

  // --- Handlers: Additional Story Sections ---
  const resetStorySecForm = () => {
    setEditingStorySecId(null);
    setStorySecForm(EMPTY_STORY_SEC_FORM);
  };

  const startEditStorySec = (sec: StorySection) => {
    setEditingStorySecId(sec.id);
    setStorySecForm({
      title: sec.title,
      tag: sec.tag || '',
      body: sec.body,
      display_order: sec.display_order,
      is_active: sec.is_active,
    });
  };

  const handleSaveStorySection = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingStorySec(true);
    try {
      const payload = {
        title: storySecForm.title.trim(),
        tag: storySecForm.tag.trim() || null,
        body: storySecForm.body.trim(),
        display_order: Number(storySecForm.display_order) || 0,
        is_active: storySecForm.is_active,
      };
      if (editingStorySecId) {
        await apiFetch<StorySection>(`/api/v1/admin/story-sections/${editingStorySecId}`, {
          method: 'PATCH',
          body: JSON.stringify(payload),
        });
        showToast('Story section updated.', 'success');
      } else {
        await apiFetch<StorySection>('/api/v1/admin/story-sections', {
          method: 'POST',
          body: JSON.stringify(payload),
        });
        showToast('New Story section added.', 'success');
      }
      resetStorySecForm();
      await loadAll();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to save story section.', 'error');
    } finally {
      setSavingStorySec(false);
    }
  };

  const handleDeleteStorySection = async (id: string) => {
    try {
      await apiFetch(`/api/v1/admin/story-sections/${id}`, { method: 'DELETE' });
      if (editingStorySecId === id) resetStorySecForm();
      await loadAll();
      showToast('Story section deleted.', 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to delete story section.', 'error');
    }
  };

  return (
    <AdminLayout>
      <SEOHead title="Ingredients & Our Story" description="Edit existing and add new Ingredients and Story sections." canonicalPath="/admin/content" noIndex />
      <div className="space-y-8">
        <div>
          <h1 className="text-3xl font-bold">Ingredients &amp; Our Story</h1>
          <p className="mt-1 text-sm text-[var(--text-muted)]">
            Edit existing soap ingredients &amp; story copy, or add new ingredient cards and story sections shown live on <code>/ingredients</code> and <code>/about</code>.
          </p>
        </div>

        {/* 1. Edit Existing (Old) Product Ingredients */}
        <section className="card-surface p-6">
          <div className="flex items-center gap-2 text-[var(--brand-primary)]">
            <Package className="h-5 w-5" />
            <h2 className="text-xl font-bold text-[var(--text-primary)]">
              Existing Product Ingredients ({prodIngredients.length})
            </h2>
          </div>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Edit the current ingredients, benefits, and weight shown for each existing soap on <code>/ingredients</code> and its product page.
          </p>

          <div className="mt-4 space-y-3">
            {prodIngredients.map((p) => (
              <div key={p.id} className="rounded-xl border border-[var(--border-subtle)] p-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="font-bold">
                      {p.name}{' '}
                      <span className="text-xs font-normal text-[var(--text-muted)]">
                        ({p.weight_grams}g)
                      </span>
                      {p.is_placeholder_data && (
                        <span className="ml-2 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-900">
                          Placeholder
                        </span>
                      )}
                    </p>
                    <p className="mt-1 text-xs text-[var(--text-muted)]">{p.ingredients}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      editingProdId === p.id ? setEditingProdId(null) : startEditProduct(p)
                    }
                    className="btn-secondary px-2.5 py-1 text-xs"
                  >
                    <Edit3 className="h-3 w-3" />
                    {editingProdId === p.id ? 'Close' : 'Edit'}
                  </button>
                </div>

                {editingProdId === p.id && (
                  <form
                    onSubmit={(e) => void handleSaveProductIngredient(e, p.id)}
                    className="mt-3 space-y-3 border-t border-[var(--border-subtle)] pt-3"
                  >
                    <div>
                      <label className="block text-xs font-semibold">Ingredients *</label>
                      <textarea
                        rows={3}
                        required
                        value={prodForm.ingredients}
                        onChange={(e) => setProdForm({ ...prodForm, ingredients: e.target.value })}
                        className="input-field mt-1 text-xs"
                      />
                    </div>
                    <div className="grid gap-3 sm:grid-cols-3">
                      <div className="sm:col-span-2">
                        <label className="block text-xs font-semibold">Benefits</label>
                        <textarea
                          rows={2}
                          value={prodForm.benefits}
                          onChange={(e) => setProdForm({ ...prodForm, benefits: e.target.value })}
                          className="input-field mt-1 text-xs"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-semibold">Weight (grams)</label>
                        <input
                          type="number"
                          min={10}
                          max={5000}
                          value={prodForm.weight_grams}
                          onChange={(e) =>
                            setProdForm({ ...prodForm, weight_grams: Number(e.target.value) })
                          }
                          className="input-field mt-1 text-xs"
                        />
                      </div>
                    </div>
                    <button type="submit" disabled={savingProd} className="btn-primary text-xs">
                      {savingProd ? 'Saving...' : `Save ${p.name} Ingredients`}
                    </button>
                  </form>
                )}
              </div>
            ))}
          </div>
        </section>

        {/* 2. Add New / Edit Custom Ingredient Highlights */}
        <section className="grid gap-6 lg:grid-cols-5">
          <form onSubmit={handleSaveIngredient} className="card-surface space-y-3 p-6 lg:col-span-2">
            <div className="flex items-center gap-2 text-[var(--brand-primary)]">
              {editingId ? <Edit3 className="h-5 w-5" /> : <Plus className="h-5 w-5" />}
              <h2 className="text-lg font-bold text-[var(--text-primary)]">
                {editingId ? 'Edit Ingredient Highlight' : 'Add New Ingredient Highlight'}
              </h2>
            </div>

            <div>
              <label htmlFor="ing-title" className="block text-xs font-semibold">Title *</label>
              <input id="ing-title" required minLength={2} maxLength={160} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="e.g. Virgin Coconut Oil" className="input-field mt-1 text-sm" />
            </div>

            <div>
              <label htmlFor="ing-subtitle" className="block text-xs font-semibold">Origin / Highlight Tag</label>
              <input id="ing-subtitle" maxLength={160} value={form.subtitle} onChange={(e) => setForm({ ...form, subtitle: e.target.value })} placeholder="e.g. Cold-pressed • Karnataka" className="input-field mt-1 text-sm" />
            </div>

            <div>
              <label htmlFor="ing-desc" className="block text-xs font-semibold">Description *</label>
              <textarea id="ing-desc" required minLength={2} maxLength={4000} rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="input-field mt-1 text-sm" />
            </div>

            <div>
              <label htmlFor="ing-benefits" className="block text-xs font-semibold">Skin Benefits</label>
              <textarea id="ing-benefits" maxLength={2000} rows={2} value={form.benefits} onChange={(e) => setForm({ ...form, benefits: e.target.value })} className="input-field mt-1 text-sm" />
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="ing-prod" className="block text-xs font-semibold">Linked Product (Optional)</label>
                <select id="ing-prod" value={form.product_id} onChange={(e) => setForm({ ...form, product_id: e.target.value })} className="input-field mt-1 text-xs">
                  <option value="">None</option>
                  {products.map((p) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="ing-order" className="block text-xs font-semibold">Display Order</label>
                <input id="ing-order" type="number" min={0} max={9999} value={form.display_order} onChange={(e) => setForm({ ...form, display_order: Number(e.target.value) })} className="input-field mt-1 text-xs" />
              </div>
            </div>

            <label className="flex items-center gap-2 text-xs font-semibold">
              <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
              Visible on /ingredients page
            </label>

            <div className="flex gap-2 pt-1">
              <button type="submit" disabled={savingIng} className="btn-primary text-xs">
                {savingIng ? 'Saving...' : editingId ? 'Update Ingredient' : 'Add Ingredient'}
              </button>
              {editingId && (
                <button type="button" onClick={resetForm} className="btn-outline text-xs">Cancel</button>
              )}
            </div>
          </form>

          <div className="card-surface p-6 lg:col-span-3">
            <div className="flex items-center gap-2 text-[var(--brand-primary)]">
              <Leaf className="h-5 w-5" />
              <h2 className="text-lg font-bold text-[var(--text-primary)]">
                Saved Ingredient Highlights ({items.length})
              </h2>
            </div>

            {items.length === 0 ? (
              <p className="mt-4 text-sm text-[var(--text-muted)]">
                No extra ingredient highlights yet. Add one on the left anytime.
              </p>
            ) : (
              <div className="mt-4 space-y-3">
                {items.map((item) => (
                  <div key={item.id} className="rounded-xl border border-[var(--border-subtle)] p-4">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="font-bold">
                          {item.title}{' '}
                          <span className="ml-1 rounded-full bg-[var(--bg-subtle)] px-2 py-0.5 text-[10px] font-semibold">
                            #{item.display_order}
                          </span>
                          {!item.is_active && (
                            <span className="ml-1 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-900">
                              Hidden
                            </span>
                          )}
                        </p>
                        {item.subtitle && <p className="text-xs text-[var(--brand-primary)]">{item.subtitle}</p>}
                      </div>
                      <div className="flex gap-1.5">
                        <button type="button" onClick={() => startEdit(item)} className="btn-secondary px-2.5 py-1 text-xs">
                          <Edit3 className="h-3 w-3" /> Edit
                        </button>
                        <button type="button" onClick={() => void handleDeleteIngredient(item.id)} className="btn-outline px-2.5 py-1 text-xs text-red-700 dark:text-red-300">
                          <Trash2 className="h-3 w-3" /> Delete
                        </button>
                      </div>
                    </div>
                    <p className="mt-2 text-xs text-[var(--text-muted)]">{item.description}</p>
                    {item.benefits && (
                      <p className="mt-1 text-xs"><strong>Benefits:</strong> {item.benefits}</p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>

        {/* 3. Main Our Story (Pre-filled with Existing Default Text) */}
        <form onSubmit={handleSaveStory} className="card-surface space-y-4 p-6">
          <div className="flex items-center gap-2 text-[var(--brand-primary)]">
            <BookOpen className="h-5 w-5" />
            <h2 className="text-xl font-bold text-[var(--text-primary)]">
              Main Our Story (Edit Existing Text on /about)
            </h2>
          </div>

          <div>
            <label htmlFor="content-story-heading" className="block text-xs font-semibold">Heading</label>
            <input id="content-story-heading" maxLength={200} value={storyHeading} onChange={(e) => setStoryHeading(e.target.value)} className="input-field mt-1" />
          </div>

          <div>
            <label htmlFor="content-story-body" className="block text-xs font-semibold">Story Body (separate paragraphs with a blank line)</label>
            <textarea id="content-story-body" rows={6} maxLength={5000} value={storyBody} onChange={(e) => setStoryBody(e.target.value)} className="input-field mt-1" />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="content-story-mission" className="block text-xs font-semibold">Our Mission</label>
              <textarea id="content-story-mission" rows={3} maxLength={2000} value={storyMission} onChange={(e) => setStoryMission(e.target.value)} className="input-field mt-1" />
            </div>
            <div>
              <label htmlFor="content-story-vision" className="block text-xs font-semibold">Our Vision</label>
              <textarea id="content-story-vision" rows={3} maxLength={2000} value={storyVision} onChange={(e) => setStoryVision(e.target.value)} className="input-field mt-1" />
            </div>
          </div>

          <button type="submit" disabled={savingStory} className="btn-primary text-xs">
            {savingStory ? 'Saving...' : 'Save Main Our Story'}
          </button>
        </form>

        {/* 4. Additional Story Sections (Add New / Edit / Delete) */}
        <section className="grid gap-6 lg:grid-cols-5">
          <form onSubmit={handleSaveStorySection} className="card-surface space-y-3 p-6 lg:col-span-2">
            <div className="flex items-center gap-2 text-[var(--brand-primary)]">
              {editingStorySecId ? <Edit3 className="h-5 w-5" /> : <Plus className="h-5 w-5" />}
              <h2 className="text-lg font-bold text-[var(--text-primary)]">
                {editingStorySecId ? 'Edit Story Section' : 'Add New Story Section'}
              </h2>
            </div>

            <div>
              <label htmlFor="sec-title" className="block text-xs font-semibold">Section Title *</label>
              <input id="sec-title" required minLength={2} maxLength={200} value={storySecForm.title} onChange={(e) => setStorySecForm({ ...storySecForm, title: e.target.value })} placeholder="e.g. Our Farmers & Sourcing" className="input-field mt-1 text-sm" />
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="sec-tag" className="block text-xs font-semibold">Label / Year Tag</label>
                <input id="sec-tag" maxLength={80} value={storySecForm.tag} onChange={(e) => setStorySecForm({ ...storySecForm, tag: e.target.value })} placeholder="e.g. 2026 Milestone" className="input-field mt-1 text-xs" />
              </div>
              <div>
                <label htmlFor="sec-order" className="block text-xs font-semibold">Display Order</label>
                <input id="sec-order" type="number" min={0} max={9999} value={storySecForm.display_order} onChange={(e) => setStorySecForm({ ...storySecForm, display_order: Number(e.target.value) })} className="input-field mt-1 text-xs" />
              </div>
            </div>

            <div>
              <label htmlFor="sec-body" className="block text-xs font-semibold">Story Text *</label>
              <textarea id="sec-body" required minLength={2} maxLength={5000} rows={4} value={storySecForm.body} onChange={(e) => setStorySecForm({ ...storySecForm, body: e.target.value })} className="input-field mt-1 text-sm" />
            </div>

            <label className="flex items-center gap-2 text-xs font-semibold">
              <input type="checkbox" checked={storySecForm.is_active} onChange={(e) => setStorySecForm({ ...storySecForm, is_active: e.target.checked })} />
              Visible on /about page
            </label>

            <div className="flex gap-2 pt-1">
              <button type="submit" disabled={savingStorySec} className="btn-primary text-xs">
                {savingStorySec ? 'Saving...' : editingStorySecId ? 'Update Story Section' : 'Add Story Section'}
              </button>
              {editingStorySecId && (
                <button type="button" onClick={resetStorySecForm} className="btn-outline text-xs">Cancel</button>
              )}
            </div>
          </form>

          <div className="card-surface p-6 lg:col-span-3">
            <div className="flex items-center gap-2 text-[var(--brand-primary)]">
              <BookOpen className="h-5 w-5" />
              <h2 className="text-lg font-bold text-[var(--text-primary)]">
                Added Story Sections ({storySections.length})
              </h2>
            </div>

            {storySections.length === 0 ? (
              <p className="mt-4 text-sm text-[var(--text-muted)]">
                No extra story sections yet. Add a new chapter on the left to show it on <code>/about</code>.
              </p>
            ) : (
              <div className="mt-4 space-y-3">
                {storySections.map((sec) => (
                  <div key={sec.id} className="rounded-xl border border-[var(--border-subtle)] p-4">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="font-bold">
                          {sec.title}{' '}
                          <span className="ml-1 rounded-full bg-[var(--bg-subtle)] px-2 py-0.5 text-[10px] font-semibold">
                            #{sec.display_order}
                          </span>
                          {!sec.is_active && (
                            <span className="ml-1 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-900">
                              Hidden
                            </span>
                          )}
                        </p>
                        {sec.tag && <p className="text-xs text-[var(--brand-primary)]">{sec.tag}</p>}
                      </div>
                      <div className="flex gap-1.5">
                        <button type="button" onClick={() => startEditStorySec(sec)} className="btn-secondary px-2.5 py-1 text-xs">
                          <Edit3 className="h-3 w-3" /> Edit
                        </button>
                        <button type="button" onClick={() => void handleDeleteStorySection(sec.id)} className="btn-outline px-2.5 py-1 text-xs text-red-700 dark:text-red-300">
                          <Trash2 className="h-3 w-3" /> Delete
                        </button>
                      </div>
                    </div>
                    <p className="mt-2 whitespace-pre-line text-xs text-[var(--text-muted)]">{sec.body}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>
      </div>
    </AdminLayout>
  );
}
