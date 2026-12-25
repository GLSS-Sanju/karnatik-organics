import { useCallback, useEffect, useState } from 'react';
import {
  ArrowDown,
  ArrowUp,
  Copy,
  Edit3,
  ExternalLink,
  Eye,
  FileText,
  Globe,
  Plus,
  Save,
  Trash2,
  X,
} from 'lucide-react';
import { apiFetch } from '../api/client';
import { PageBlockRenderer } from '../components/PageBlockRenderer';
import { SEOHead } from '../components/SEOHead';
import { useToast } from '../context/ToastContext';
import type { CustomPageAdminItem, HomepagePickerOptions, PageBlockData, PageBlockType } from '../types';
import { AdminLayout } from './AdminLayout';

const BLOCK_CATALOG: Array<{ type: PageBlockType; label: string; desc: string }> = [
  { type: 'banner_slider', label: 'Banner Slider', desc: 'Homepage slider or custom slides' },
  { type: 'heading_text', label: 'Heading & Text', desc: 'Title, paragraph, and optional button' },
  { type: 'image', label: 'Image', desc: 'Uploaded WebP photo with caption' },
  { type: 'video', label: 'Video', desc: 'WebM/MP4 video player block' },
  { type: 'product_grid', label: 'Product Grid', desc: 'Live products or featured filter' },
  { type: 'offer_strip', label: 'Offer Strip', desc: 'Promo band with optional live coupon' },
  { type: 'scrolling_strip', label: 'Scrolling Strip', desc: 'Custom news-ticker marquee' },
  { type: 'faq', label: 'FAQ', desc: 'Accessible Q&A accordion items' },
  { type: 'contact_form', label: 'Contact Form', desc: 'Saves to admin contact inbox' },
];

function makeId(): string {
  return Math.random().toString(36).slice(2, 10);
}

function makeDefaultBlock(type: PageBlockType): PageBlockData {
  switch (type) {
    case 'banner_slider':
      return { id: makeId(), type, use_homepage_banners: true, autoplay_seconds: 5, slides: [] };
    case 'heading_text':
      return {
        id: makeId(),
        type,
        heading: 'Section Heading',
        subheading: '',
        body: 'Write your story, craft notes, or seasonal message here.',
        align: 'center',
        button_label: '',
        button_link: '',
      };
    case 'image':
      return { id: makeId(), type, image_url: '', alt_text: '', caption: '', link_url: '', width_style: 'contained' };
    case 'video':
      return { id: makeId(), type, title: 'Featured Video', webm_path: '', mp4_path: '', poster_path: '', autoplay_muted: false };
    case 'product_grid':
      return { id: makeId(), type, heading: 'Featured Collection', product_ids: [], category_slug: '', only_featured: true, columns: 4 };
    case 'offer_strip':
      return { id: makeId(), type, heading: 'Seasonal Offer', highlight_text: 'Limited-time savings on handmade essentials.', coupon_id: null, button_label: 'Shop Now', button_link: '/shop' };
    case 'scrolling_strip':
      return { id: makeId(), type, direction: 'rtl', speed_seconds: 28, separator: '•', items: ['Handmade in Small Batches', 'Free from Parabens & Sulfates'] };
    case 'faq':
      return { id: makeId(), type, heading: 'Frequently Asked Questions', items: [{ question: 'How are your products crafted?', answer: 'In small batches with thoughtfully selected botanical ingredients.' }] };
    case 'contact_form':
      return { id: makeId(), type, heading: 'Get in Touch', intro_text: 'Send us your question and our team will reply promptly.' };
  }
}

function slugify(text: string): string {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 80);
}

export function AdminPagesPage() {
  const { showToast } = useToast();
  const [pages, setPages] = useState<CustomPageAdminItem[]>([]);
  const [options, setOptions] = useState<HomepagePickerOptions>({ products: [], coupons: [] });
  const [loading, setLoading] = useState(true);
  const [editingPage, setEditingPage] = useState<CustomPageAdminItem | null>(null);
  const [selectedBlockIdx, setSelectedBlockIdx] = useState<number | null>(null);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [uploadingImage, setUploadingImage] = useState(false);

  const loadPages = useCallback(async () => {
    setLoading(true);
    try {
      const [rows, opts] = await Promise.all([
        apiFetch<CustomPageAdminItem[]>('/api/v1/admin/pages'),
        apiFetch<HomepagePickerOptions>('/api/v1/admin/homepage-options').catch(() => ({
          products: [],
          coupons: [],
        })),
      ]);
      setPages(Array.isArray(rows) ? rows : []);
      setOptions(opts);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to load pages.', 'error');
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    void loadPages();
  }, [loadPages]);

  const startNewPage = () => {
    setEditingPage({
      id: '',
      title: 'New Custom Page',
      slug: `page-${Date.now().toString(36).slice(-5)}`,
      status: 'draft',
      show_in_menu: false,
      menu_label: '',
      menu_order: pages.length,
      seo_title: '',
      seo_description: '',
      blocks: [makeDefaultBlock('heading_text')],
      has_unpublished_changes: false,
      published_at: null,
      created_at: '',
      updated_at: '',
    });
    setSelectedBlockIdx(0);
  };

  const openEditor = async (pageId: string) => {
    try {
      const detail = await apiFetch<CustomPageAdminItem>(`/api/v1/admin/pages/${pageId}`);
      setEditingPage(detail);
      setSelectedBlockIdx(detail.blocks.length > 0 ? 0 : null);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to open page.', 'error');
    }
  };

  const handleSaveDraft = async (): Promise<CustomPageAdminItem | null> => {
    if (!editingPage) return null;
    setSaving(true);
    try {
      const payload = {
        title: editingPage.title.trim(),
        slug: slugify(editingPage.slug || editingPage.title),
        show_in_menu: editingPage.show_in_menu,
        menu_label: editingPage.menu_label?.trim() || null,
        menu_order: Number(editingPage.menu_order) || 0,
        seo_title: editingPage.seo_title?.trim() || null,
        seo_description: editingPage.seo_description?.trim() || null,
        blocks: editingPage.blocks,
      };
      const saved = editingPage.id
        ? await apiFetch<CustomPageAdminItem>(`/api/v1/admin/pages/${editingPage.id}`, {
            method: 'PATCH',
            body: JSON.stringify(payload),
          })
        : await apiFetch<CustomPageAdminItem>('/api/v1/admin/pages', {
            method: 'POST',
            body: JSON.stringify(payload),
          });
      setEditingPage(saved);
      await loadPages();
      showToast('Draft saved.', 'success');
      return saved;
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to save draft.', 'error');
      return null;
    } finally {
      setSaving(false);
    }
  };

  const handlePublish = async () => {
    const saved = await handleSaveDraft();
    if (!saved) return;
    try {
      const pub = await apiFetch<CustomPageAdminItem>(`/api/v1/admin/pages/${saved.id}/publish`, {
        method: 'POST',
      });
      setEditingPage(pub);
      await loadPages();
      showToast(`Published live at /p/${pub.slug}!`, 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to publish page.', 'error');
    }
  };

  const handleUnpublish = async (pageId: string) => {
    try {
      const updated = await apiFetch<CustomPageAdminItem>(`/api/v1/admin/pages/${pageId}/unpublish`, {
        method: 'POST',
      });
      if (editingPage?.id === pageId) setEditingPage(updated);
      await loadPages();
      showToast('Page moved back to draft.', 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to unpublish page.', 'error');
    }
  };

  const handleDuplicatePage = async (pageId: string) => {
    try {
      await apiFetch(`/api/v1/admin/pages/${pageId}/duplicate`, { method: 'POST' });
      await loadPages();
      showToast('Page duplicated as draft.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to duplicate page.', 'error');
    }
  };

  const handleDeletePage = async (page: CustomPageAdminItem) => {
    if (!window.confirm(`Delete page "${page.title}" permanently?`)) return;
    try {
      await apiFetch(`/api/v1/admin/pages/${page.id}`, { method: 'DELETE' });
      if (editingPage?.id === page.id) setEditingPage(null);
      await loadPages();
      showToast('Page deleted.', 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to delete page.', 'error');
    }
  };

  // --- Block operations ---
  const addBlock = (type: PageBlockType) => {
    if (!editingPage) return;
    const next = [...editingPage.blocks, makeDefaultBlock(type)];
    setEditingPage({ ...editingPage, blocks: next });
    setSelectedBlockIdx(next.length - 1);
  };

  const moveBlock = (idx: number, delta: -1 | 1) => {
    if (!editingPage) return;
    const nextIdx = idx + delta;
    if (nextIdx < 0 || nextIdx >= editingPage.blocks.length) return;
    const copy = [...editingPage.blocks];
    const [item] = copy.splice(idx, 1);
    copy.splice(nextIdx, 0, item);
    setEditingPage({ ...editingPage, blocks: copy });
    setSelectedBlockIdx(nextIdx);
  };

  const duplicateBlock = (idx: number) => {
    if (!editingPage) return;
    const orig = editingPage.blocks[idx];
    const clone = { ...JSON.parse(JSON.stringify(orig)), id: makeId() };
    const copy = [...editingPage.blocks];
    copy.splice(idx + 1, 0, clone);
    setEditingPage({ ...editingPage, blocks: copy });
    setSelectedBlockIdx(idx + 1);
  };

  const deleteBlock = (idx: number) => {
    if (!editingPage) return;
    const next = editingPage.blocks.filter((_, i) => i !== idx);
    setEditingPage({ ...editingPage, blocks: next });
    setSelectedBlockIdx(next.length > 0 ? Math.min(idx, next.length - 1) : null);
  };

  const updateSelectedBlock = (patch: Record<string, unknown>) => {
    if (!editingPage || selectedBlockIdx === null) return;
    const next = editingPage.blocks.map((b, i) => (i === selectedBlockIdx ? { ...b, ...patch } : b));
    setEditingPage({ ...editingPage, blocks: next });
  };

  const handleUploadBlockImage = async (file: File) => {
    setUploadingImage(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await apiFetch<{ url: string }>('/api/v1/admin/pages/media/image', {
        method: 'POST',
        body: fd,
      });
      updateSelectedBlock({ image_url: res.url });
      showToast('Image uploaded & converted to WebP.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to upload image.', 'error');
    } finally {
      setUploadingImage(false);
    }
  };

  const activeBlock =
    editingPage && selectedBlockIdx !== null ? editingPage.blocks[selectedBlockIdx] : null;

  return (
    <AdminLayout>
      <SEOHead title="Page Builder | Karnatik Admin" description="Build custom storefront pages." canonicalPath="/admin/pages" noIndex />

      {!editingPage ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="flex items-center gap-2 text-2xl font-bold sm:text-3xl">
                <FileText className="h-6 w-6 text-[var(--brand-primary)]" aria-hidden="true" />
                Page Builder
              </h1>
              <p className="mt-1 text-xs text-[var(--text-muted)]">
                Create custom landing pages (e.g. Deepavali Sale, Gift Boxes, Lip Balm Launch) from safe structured sections. Zero raw scripts allowed.
              </p>
            </div>
            <button type="button" onClick={startNewPage} className="btn-primary text-xs">
              <Plus className="h-4 w-4" aria-hidden="true" />
              Create New Page
            </button>
          </div>

          {loading ? (
            <p className="mt-6 text-sm text-[var(--text-muted)]">Loading pages...</p>
          ) : pages.length === 0 ? (
            <div className="card-surface mt-6 p-10 text-center">
              <FileText className="mx-auto h-10 w-10 text-[var(--text-muted)] opacity-60" />
              <p className="mt-3 text-sm font-semibold">No custom pages yet</p>
              <p className="mt-1 text-xs text-[var(--text-muted)]">
                Click &quot;Create New Page&quot; to build your first storefront page.
              </p>
            </div>
          ) : (
            <div className="card-surface mt-6 overflow-x-auto">
              <table className="w-full min-w-[680px] text-left text-xs">
                <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-subtle)]/50 text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                  <tr>
                    <th className="px-4 py-3">Title &amp; URL</th>
                    <th className="px-4 py-3">Sections</th>
                    <th className="px-4 py-3">Menu</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {pages.map((p) => (
                    <tr key={p.id} className="hover:bg-[var(--bg-subtle)]/30">
                      <td className="px-4 py-3">
                        <p className="font-bold text-[var(--text-primary)]">{p.title}</p>
                        <p className="font-mono text-[11px] text-[var(--text-muted)]">/p/{p.slug}</p>
                      </td>
                      <td className="px-4 py-3">{p.blocks.length} section(s)</td>
                      <td className="px-4 py-3">{p.show_in_menu ? `Yes (${p.menu_label || p.title})` : 'Hidden'}</td>
                      <td className="px-4 py-3">
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase ${
                            p.status === 'published'
                              ? 'bg-emerald-600 text-white'
                              : 'bg-[var(--bg-subtle)] text-[var(--text-muted)]'
                          }`}
                        >
                          {p.status}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          {p.status === 'published' && (
                            <a
                              href={`/p/${p.slug}`}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="rounded-lg border border-[var(--border-subtle)] p-1.5 hover:bg-[var(--bg-subtle)]"
                              title="Open live page"
                            >
                              <ExternalLink className="h-3.5 w-3.5" />
                            </a>
                          )}
                          <button type="button" onClick={() => void openEditor(p.id)} className="btn-secondary px-2.5 py-1 text-[11px]">
                            <Edit3 className="h-3 w-3" /> Edit
                          </button>
                          <button type="button" onClick={() => void handleDuplicatePage(p.id)} className="rounded-lg border border-[var(--border-subtle)] p-1.5" title="Duplicate page">
                            <Copy className="h-3.5 w-3.5" />
                          </button>
                          <button type="button" onClick={() => void handleDeletePage(p)} className="rounded-lg border border-red-200 p-1.5 text-[var(--status-danger)]" title="Delete page">
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      ) : (
        <div className="space-y-4">
          {/* Top toolbar */}
          <div className="card-surface flex flex-wrap items-center justify-between gap-3 p-4">
            <div className="flex items-center gap-2">
              <button type="button" onClick={() => setEditingPage(null)} className="btn-secondary px-3 py-1.5 text-xs">
                ← All Pages
              </button>
              <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase ${editingPage.status === 'published' ? 'bg-emerald-600 text-white' : 'bg-[var(--bg-subtle)] text-[var(--text-muted)]'}`}>
                {editingPage.status}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button type="button" onClick={() => setPreviewOpen(true)} className="btn-secondary px-3 py-1.5 text-xs">
                <Eye className="h-3.5 w-3.5" /> Preview
              </button>
              <button type="button" disabled={saving} onClick={() => void handleSaveDraft()} className="btn-secondary px-3 py-1.5 text-xs">
                <Save className="h-3.5 w-3.5" /> {saving ? 'Saving...' : 'Save Draft'}
              </button>
              {editingPage.status === 'published' && editingPage.id && (
                <button type="button" onClick={() => void handleUnpublish(editingPage.id)} className="btn-secondary px-3 py-1.5 text-xs">
                  Unpublish
                </button>
              )}
              <button type="button" disabled={saving} onClick={() => void handlePublish()} className="btn-primary px-4 py-1.5 text-xs">
                <Globe className="h-3.5 w-3.5" /> Publish
              </button>
            </div>
          </div>

          {/* Page Settings & SEO */}
          <div className="card-surface grid gap-3 p-4 text-xs sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="font-semibold">Page Title</label>
              <input
                value={editingPage.title}
                onChange={(e) => setEditingPage({ ...editingPage, title: e.target.value })}
                className="input-field mt-1"
              />
            </div>
            <div>
              <label className="font-semibold">URL Slug (/p/{editingPage.slug})</label>
              <input
                value={editingPage.slug}
                onChange={(e) => setEditingPage({ ...editingPage, slug: slugify(e.target.value) })}
                className="input-field mt-1 font-mono"
              />
            </div>
            <div>
              <label className="font-semibold">SEO Title</label>
              <input
                value={editingPage.seo_title || ''}
                onChange={(e) => setEditingPage({ ...editingPage, seo_title: e.target.value })}
                className="input-field mt-1"
              />
            </div>
            <div>
              <label className="font-semibold">SEO Description</label>
              <input
                value={editingPage.seo_description || ''}
                onChange={(e) => setEditingPage({ ...editingPage, seo_description: e.target.value })}
                className="input-field mt-1"
              />
            </div>
            <label className="flex items-center gap-2 font-semibold sm:col-span-2">
              <input
                type="checkbox"
                checked={editingPage.show_in_menu}
                onChange={(e) => setEditingPage({ ...editingPage, show_in_menu: e.target.checked })}
              />
              Show this page in the storefront navigation menu
            </label>
            {editingPage.show_in_menu && (
              <>
                <div>
                  <label className="font-semibold">Menu Label</label>
                  <input
                    value={editingPage.menu_label || ''}
                    onChange={(e) => setEditingPage({ ...editingPage, menu_label: e.target.value })}
                    placeholder={editingPage.title}
                    className="input-field mt-1"
                  />
                </div>
                <div>
                  <label className="font-semibold">Menu Order</label>
                  <input
                    type="number"
                    min={0}
                    max={999}
                    value={editingPage.menu_order}
                    onChange={(e) => setEditingPage({ ...editingPage, menu_order: Number(e.target.value) })}
                    className="input-field mt-1"
                  />
                </div>
              </>
            )}
          </div>

          <div className="grid gap-4 lg:grid-cols-12">
            {/* Add Section Library */}
            <div className="card-surface space-y-2 p-4 lg:col-span-3">
              <p className="text-xs font-bold uppercase tracking-wider text-[var(--text-muted)]">Add Section</p>
              {BLOCK_CATALOG.map((item) => (
                <button
                  key={item.type}
                  type="button"
                  onClick={() => addBlock(item.type)}
                  className="flex w-full items-center justify-between rounded-xl border border-[var(--border-subtle)] p-2.5 text-left text-xs transition-colors hover:bg-[var(--bg-subtle)]"
                >
                  <div>
                    <p className="font-semibold">{item.label}</p>
                    <p className="text-[10px] text-[var(--text-muted)]">{item.desc}</p>
                  </div>
                  <Plus className="h-3.5 w-3.5 shrink-0 text-[var(--brand-primary)]" />
                </button>
              ))}
            </div>

            {/* Section Order List */}
            <div className="card-surface space-y-2 p-4 lg:col-span-4">
              <p className="text-xs font-bold uppercase tracking-wider text-[var(--text-muted)]">
                Page Sections ({editingPage.blocks.length})
              </p>
              {editingPage.blocks.length === 0 ? (
                <p className="py-6 text-center text-xs text-[var(--text-muted)]">Add a section from the left panel.</p>
              ) : (
                editingPage.blocks.map((blk, idx) => (
                  <div
                    key={blk.id}
                    onClick={() => setSelectedBlockIdx(idx)}
                    className={`flex cursor-pointer items-center justify-between gap-2 rounded-xl border p-2.5 text-xs ${
                      selectedBlockIdx === idx
                        ? 'border-[var(--brand-primary)] bg-[var(--accent-pastel)]/40'
                        : 'border-[var(--border-subtle)] hover:bg-[var(--bg-subtle)]/50'
                    }`}
                  >
                    <div className="min-w-0">
                      <p className="font-bold capitalize">{blk.type.replace('_', ' ')}</p>
                      <p className="truncate text-[10px] text-[var(--text-muted)]">
                        {String(blk.heading || blk.title || blk.caption || `Section ${idx + 1}`)}
                      </p>
                    </div>
                    <div className="flex shrink-0 items-center gap-1" onClick={(e) => e.stopPropagation()}>
                      <button type="button" disabled={idx === 0} onClick={() => moveBlock(idx, -1)} aria-label="Move up" className="rounded border border-[var(--border-subtle)] p-1 disabled:opacity-30"><ArrowUp className="h-3 w-3" /></button>
                      <button type="button" disabled={idx === editingPage.blocks.length - 1} onClick={() => moveBlock(idx, 1)} aria-label="Move down" className="rounded border border-[var(--border-subtle)] p-1 disabled:opacity-30"><ArrowDown className="h-3 w-3" /></button>
                      <button type="button" onClick={() => duplicateBlock(idx)} aria-label="Duplicate section" className="rounded border border-[var(--border-subtle)] p-1"><Copy className="h-3 w-3" /></button>
                      <button type="button" onClick={() => deleteBlock(idx)} aria-label="Delete section" className="rounded border border-red-200 p-1 text-[var(--status-danger)]"><Trash2 className="h-3 w-3" /></button>
                    </div>
                  </div>
                ))
              )}
            </div>

            {/* Section Inspector */}
            <div className="card-surface space-y-3 p-4 text-xs lg:col-span-5">
              <p className="font-bold uppercase tracking-wider text-[var(--text-muted)]">Section Settings</p>
              {!activeBlock ? (
                <p className="text-[var(--text-muted)]">Select a section to edit its content.</p>
              ) : (
                <>
                  {(activeBlock.type === 'heading_text' || activeBlock.type === 'product_grid' || activeBlock.type === 'offer_strip' || activeBlock.type === 'faq' || activeBlock.type === 'contact_form') && (
                    <div>
                      <label className="font-semibold">Heading</label>
                      <input value={String(activeBlock.heading || '')} onChange={(e) => updateSelectedBlock({ heading: e.target.value })} className="input-field mt-1" />
                    </div>
                  )}

                  {activeBlock.type === 'heading_text' && (
                    <>
                      <div>
                        <label className="font-semibold">Subheading</label>
                        <input value={String(activeBlock.subheading || '')} onChange={(e) => updateSelectedBlock({ subheading: e.target.value })} className="input-field mt-1" />
                      </div>
                      <div>
                        <label className="font-semibold">Body Text</label>
                        <textarea rows={4} value={String(activeBlock.body || '')} onChange={(e) => updateSelectedBlock({ body: e.target.value })} className="input-field mt-1" />
                      </div>
                      <div className="grid grid-cols-2 gap-2">
                        <select value={String(activeBlock.align || 'left')} onChange={(e) => updateSelectedBlock({ align: e.target.value })} className="input-field">
                          <option value="left">Align Left</option>
                          <option value="center">Align Center</option>
                        </select>
                        <input placeholder="Button label" value={String(activeBlock.button_label || '')} onChange={(e) => updateSelectedBlock({ button_label: e.target.value })} className="input-field" />
                      </div>
                      <input placeholder="Button link (/shop)" value={String(activeBlock.button_link || '')} onChange={(e) => updateSelectedBlock({ button_link: e.target.value })} className="input-field" />
                    </>
                  )}

                  {activeBlock.type === 'image' && (
                    <>
                      <label className="block font-semibold">
                        Upload Image (JPG/PNG/WebP/HEIC → WebP)
                        <input
                          type="file"
                          disabled={uploadingImage}
                          accept=".jpg,.jpeg,.png,.webp,.heic,.heif,image/jpeg,image/png,image/webp,image/heic,image/heif"
                          onChange={(e) => {
                            const f = e.target.files?.[0];
                            if (f) void handleUploadBlockImage(f);
                          }}
                          className="input-field mt-1 py-1.5"
                        />
                      </label>
                      <input placeholder="Image URL (/media/... or /images/...)" value={String(activeBlock.image_url || '')} onChange={(e) => updateSelectedBlock({ image_url: e.target.value })} className="input-field" />
                      <input placeholder="Alt text" value={String(activeBlock.alt_text || '')} onChange={(e) => updateSelectedBlock({ alt_text: e.target.value })} className="input-field" />
                      <input placeholder="Caption (optional)" value={String(activeBlock.caption || '')} onChange={(e) => updateSelectedBlock({ caption: e.target.value })} className="input-field" />
                      <select value={String(activeBlock.width_style || 'contained')} onChange={(e) => updateSelectedBlock({ width_style: e.target.value })} className="input-field">
                        <option value="contained">Contained width</option>
                        <option value="wide">Wide width</option>
                      </select>
                    </>
                  )}

                  {activeBlock.type === 'video' && (
                    <>
                      <input placeholder="Video title" value={String(activeBlock.title || '')} onChange={(e) => updateSelectedBlock({ title: e.target.value })} className="input-field" />
                      <input placeholder="WebM path (/media/home/videos/...)" value={String(activeBlock.webm_path || '')} onChange={(e) => updateSelectedBlock({ webm_path: e.target.value })} className="input-field" />
                      <input placeholder="MP4 fallback path (/media/home/videos/...)" value={String(activeBlock.mp4_path || '')} onChange={(e) => updateSelectedBlock({ mp4_path: e.target.value })} className="input-field" />
                      <input placeholder="Poster WebP path (optional)" value={String(activeBlock.poster_path || '')} onChange={(e) => updateSelectedBlock({ poster_path: e.target.value })} className="input-field" />
                      <label className="flex items-center gap-2"><input type="checkbox" checked={Boolean(activeBlock.autoplay_muted)} onChange={(e) => updateSelectedBlock({ autoplay_muted: e.target.checked })} /> Autoplay muted &amp; looped</label>
                    </>
                  )}

                  {activeBlock.type === 'product_grid' && (
                    <>
                      <label className="flex items-center gap-2"><input type="checkbox" checked={Boolean(activeBlock.only_featured)} onChange={(e) => updateSelectedBlock({ only_featured: e.target.checked })} /> Show featured products only</label>
                      <input placeholder="Category slug filter (optional)" value={String(activeBlock.category_slug || '')} onChange={(e) => updateSelectedBlock({ category_slug: e.target.value })} className="input-field" />
                      <select value={Number(activeBlock.columns || 4)} onChange={(e) => updateSelectedBlock({ columns: Number(e.target.value) })} className="input-field">
                        {[2, 3, 4, 5].map((c) => <option key={c} value={c}>{c} columns on desktop</option>)}
                      </select>
                      <p className="text-[10px] text-[var(--text-muted)]">Or pick specific live products ({options.products.length} available):</p>
                      <div className="max-h-36 space-y-1 overflow-y-auto rounded-lg border border-[var(--border-subtle)] p-2">
                        {options.products.map((prod) => {
                          const ids = Array.isArray(activeBlock.product_ids) ? activeBlock.product_ids.map(String) : [];
                          const checked = ids.includes(prod.id);
                          return (
                            <label key={prod.id} className="flex items-center gap-2 text-[11px]">
                              <input
                                type="checkbox"
                                checked={checked}
                                onChange={() =>
                                  updateSelectedBlock({
                                    product_ids: checked ? ids.filter((x) => x !== prod.id) : [...ids, prod.id],
                                  })
                                }
                              />
                              {prod.name}
                            </label>
                          );
                        })}
                      </div>
                    </>
                  )}

                  {activeBlock.type === 'offer_strip' && (
                    <>
                      <input placeholder="Highlight text" value={String(activeBlock.highlight_text || '')} onChange={(e) => updateSelectedBlock({ highlight_text: e.target.value })} className="input-field" />
                      <select value={String(activeBlock.coupon_id || '')} onChange={(e) => updateSelectedBlock({ coupon_id: e.target.value || null })} className="input-field">
                        <option value="">No linked coupon</option>
                        {options.coupons.map((c) => <option key={c.id} value={c.id}>{c.code} ({c.is_live ? 'live' : 'inactive/expired'})</option>)}
                      </select>
                      <input placeholder="Button label" value={String(activeBlock.button_label || '')} onChange={(e) => updateSelectedBlock({ button_label: e.target.value })} className="input-field" />
                      <input placeholder="Button link (/shop)" value={String(activeBlock.button_link || '')} onChange={(e) => updateSelectedBlock({ button_link: e.target.value })} className="input-field" />
                    </>
                  )}

                  {activeBlock.type === 'scrolling_strip' && (
                    <>
                      <div className="grid grid-cols-3 gap-2">
                        <select value={String(activeBlock.direction || 'rtl')} onChange={(e) => updateSelectedBlock({ direction: e.target.value })} className="input-field">
                          <option value="rtl">Right → Left</option>
                          <option value="ltr">Left → Right</option>
                        </select>
                        <input type="number" min={8} max={120} value={Number(activeBlock.speed_seconds || 28)} onChange={(e) => updateSelectedBlock({ speed_seconds: Number(e.target.value) })} className="input-field" />
                        <input value={String(activeBlock.separator || '•')} onChange={(e) => updateSelectedBlock({ separator: e.target.value })} className="input-field" />
                      </div>
                      <label className="font-semibold">Messages (one per line)</label>
                      <textarea
                        rows={4}
                        value={Array.isArray(activeBlock.items) ? activeBlock.items.join('\n') : ''}
                        onChange={(e) => updateSelectedBlock({ items: e.target.value.split('\n').filter((x) => x.trim()) })}
                        className="input-field"
                      />
                    </>
                  )}

                  {activeBlock.type === 'faq' && (
                    <>
                      <p className="text-[11px] text-[var(--text-muted)]">Q&amp;A items (one per line: Question | Answer)</p>
                      <textarea
                        rows={5}
                        value={
                          Array.isArray(activeBlock.items)
                            ? activeBlock.items
                                .map((qa: Record<string, unknown>) => `${qa.question || ''} | ${qa.answer || ''}`)
                                .join('\n')
                            : ''
                        }
                        onChange={(e) =>
                          updateSelectedBlock({
                            items: e.target.value
                              .split('\n')
                              .map((line) => {
                                const [q, ...rest] = line.split('|');
                                return { question: (q || '').trim(), answer: rest.join('|').trim() };
                              })
                              .filter((x) => x.question && x.answer),
                          })
                        }
                        className="input-field"
                      />
                    </>
                  )}

                  {activeBlock.type === 'contact_form' && (
                    <textarea rows={3} placeholder="Intro text" value={String(activeBlock.intro_text || '')} onChange={(e) => updateSelectedBlock({ intro_text: e.target.value })} className="input-field" />
                  )}

                  {activeBlock.type === 'banner_slider' && (
                    <label className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        checked={activeBlock.use_homepage_banners !== false}
                        onChange={(e) => updateSelectedBlock({ use_homepage_banners: e.target.checked })}
                      />
                      Reuse active homepage banners from /admin/banners
                    </label>
                  )}
                </>
              )}
            </div>
          </div>

          {/* Live Preview Modal */}
          {previewOpen && (
            <div role="dialog" aria-modal="true" className="fixed inset-0 z-50 flex flex-col bg-[var(--bg-primary)]">
              <div className="flex items-center justify-between border-b border-[var(--border-subtle)] bg-[var(--bg-surface)] px-5 py-3">
                <span className="text-sm font-bold">Live Preview: {editingPage.title} (/p/{editingPage.slug})</span>
                <button type="button" onClick={() => setPreviewOpen(false)} className="btn-secondary px-3 py-1.5 text-xs">
                  <X className="h-4 w-4" /> Close Preview
                </button>
              </div>
              <div className="flex-1 overflow-y-auto">
                <PageBlockRenderer blocks={editingPage.blocks} />
              </div>
            </div>
          )}
        </div>
      )}
    </AdminLayout>
  );
}
