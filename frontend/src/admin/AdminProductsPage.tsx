import React, { useEffect, useState } from 'react';
import { ImagePlus, Pencil, Plus, Trash2, X } from 'lucide-react';
import { apiFetch, formatInr } from '../api/client';
import { ConfirmModal } from '../components/ConfirmModal';
import { SEOHead } from '../components/SEOHead';
import { useAdminAuth } from '../context/AdminAuthContext';
import { useToast } from '../context/ToastContext';
import type { AdminReviewItem, Category, ProductDetail, ProductSummary } from '../types';
import { AdminLayout } from './AdminLayout';
import { ProductMediaManager } from './ProductMediaManager';

interface ProductFormState {
  id?: string;
  category_id: string;
  sku: string;
  name: string;
  slug: string;
  short_description: string;
  description: string;
  price_inr: string;
  discount_percent: string;
  cost_price_inr: string;
  gst_percent: string;
  hsn_code: string;
  weight_grams: string;
  ingredients: string;
  benefits: string;
  usage_instructions: string;
  storage_instructions: string;
  initial_stock: string;
  low_stock_threshold: string;
  is_featured: boolean;
  is_bestseller: boolean;
  is_active: boolean;
  is_placeholder_data: boolean;
}

export function AdminProductsPage() {
  const { hasPermission } = useAdminAuth();
  const { showToast } = useToast();
  const canManageInvestments = hasPermission('investments.manage');

  const [products, setProducts] = useState<ProductSummary[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [reviews, setReviews] = useState<AdminReviewItem[]>([]);
  const [editing, setEditing] = useState<ProductFormState | null>(null);
  const [editingImages, setEditingImages] = useState<ProductDetail['images']>([]);
  const [draftPhotos, setDraftPhotos] = useState<Array<{ file: File; previewUrl: string }>>([]);
  const [deleteTarget, setDeleteTarget] = useState<ProductSummary | null>(null);
  const [newCategoryName, setNewCategoryName] = useState('');
  const [inlineCategoryName, setInlineCategoryName] = useState('');
  const [addingCategory, setAddingCategory] = useState(false);
  const [busy, setBusy] = useState(false);

  const loadData = async () => {
    const [prods, cats, revs] = await Promise.all([
      apiFetch<ProductSummary[]>('/api/v1/admin/products'),
      apiFetch<Category[]>('/api/v1/admin/categories'),
      apiFetch<AdminReviewItem[]>('/api/v1/admin/reviews').catch(() => []),
    ]);
    setProducts(prods);
    setCategories(cats);
    setReviews(revs);
  };

  const handleToggleReviewApproval = async (rev: AdminReviewItem) => {
    try {
      const updated = await apiFetch<AdminReviewItem>(`/api/v1/admin/reviews/${rev.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_approved: !rev.is_approved }),
      });
      setReviews((prev) => prev.map((item) => (item.id === rev.id ? updated : item)));
      showToast(
        updated.is_approved ? 'Review approved and visible on storefront.' : 'Review hidden from storefront.',
        'info',
      );
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to update review.', 'error');
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  const clearDraftPhotos = () => {
    setDraftPhotos((prev) => {
      for (const item of prev) URL.revokeObjectURL(item.previewUrl);
      return [];
    });
  };

  const handleSelectDraftPhotos = (e: React.ChangeEvent<HTMLInputElement>) => {
    const picked = Array.from(e.target.files || []);
    e.target.value = '';
    if (!picked.length) return;
    setDraftPhotos((prev) => {
      const remaining = Math.max(0, 20 - prev.length);
      if (picked.length > remaining) {
        showToast('Maximum of 20 photos allowed per product.', 'error');
      }
      const nextItems = picked.slice(0, remaining).map((file) => ({
        file,
        previewUrl: URL.createObjectURL(file),
      }));
      return [...prev, ...nextItems];
    });
  };

  const handleRemoveDraftPhoto = (idx: number) => {
    setDraftPhotos((prev) => {
      const target = prev[idx];
      if (target) URL.revokeObjectURL(target.previewUrl);
      return prev.filter((_, i) => i !== idx);
    });
  };

  const startCreate = () => {
    clearDraftPhotos();
    setEditingImages([]);
    setInlineCategoryName('');
    setEditing({
      category_id: categories[0]?.id || '',
      sku: '',
      name: '',
      slug: '',
      short_description: '',
      description: '',
      price_inr: '199.00',
      discount_percent: '0.00',
      cost_price_inr: '0.00',
      gst_percent: '',
      hsn_code: '',
      weight_grams: '100',
      ingredients: '',
      benefits: '',
      usage_instructions: 'Use as directed on the product label.',
      storage_instructions: 'Store in a cool, dry place away from direct heat and moisture.',
      initial_stock: '10',
      low_stock_threshold: '5',
      is_featured: false,
      is_bestseller: false,
      is_active: true,
      is_placeholder_data: false,
    });
  };

  const startEdit = async (prod: ProductSummary) => {
    clearDraftPhotos();
    setInlineCategoryName('');
    const detail = await apiFetch<ProductDetail>(`/api/v1/admin/products/${prod.id}`);
    setEditingImages(detail.images);
    setEditing({
      id: detail.id,
      category_id: detail.category_id,
      sku: detail.sku,
      name: detail.name,
      slug: detail.slug,
      short_description: detail.short_description,
      description: detail.description,
      price_inr: String(detail.price_inr),
      discount_percent: String(detail.discount_percent ?? '0.00'),
      cost_price_inr: String(detail.cost_price_inr ?? '0.00'),
      gst_percent: detail.gst_percent != null ? String(detail.gst_percent) : '',
      hsn_code: detail.hsn_code || '',
      weight_grams: String(detail.weight_grams),
      ingredients: detail.ingredients,
      benefits: detail.benefits,
      usage_instructions: detail.usage_instructions,
      storage_instructions: detail.storage_instructions,
      initial_stock: String(detail.available_quantity),
      low_stock_threshold: '5',
      is_featured: detail.is_featured,
      is_bestseller: detail.is_bestseller,
      is_active: detail.is_active,
      is_placeholder_data: detail.is_placeholder_data,
    });
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    setBusy(true);
    try {
      if (editing.id) {
        await apiFetch(`/api/v1/admin/products/${editing.id}`, {
          method: 'PATCH',
          body: JSON.stringify({
            category_id: editing.category_id,
            sku: editing.sku.trim(),
            name: editing.name.trim(),
            slug: editing.slug.trim() || null,
            short_description: editing.short_description.trim(),
            description: editing.description.trim(),
            price_inr: Number(editing.price_inr),
            discount_percent: Number(editing.discount_percent || 0),
            ...(canManageInvestments
              ? { cost_price_inr: Number(editing.cost_price_inr || 0) }
              : {}),
            gst_percent: editing.gst_percent.trim() === '' ? null : Number(editing.gst_percent),
            hsn_code: editing.hsn_code.trim() || null,
            weight_grams: Number(editing.weight_grams),
            ingredients: editing.ingredients.trim(),
            benefits: editing.benefits.trim(),
            usage_instructions: editing.usage_instructions.trim(),
            storage_instructions: editing.storage_instructions.trim(),
            is_featured: editing.is_featured,
            is_bestseller: editing.is_bestseller,
            is_active: editing.is_active,
            is_placeholder_data: editing.is_placeholder_data,
          }),
        });
        showToast('Product updated.', 'success');
      } else {
        if (!editing.category_id) {
          showToast('Please select or create a category first.', 'error');
          setBusy(false);
          return;
        }
        const created = await apiFetch<ProductDetail>('/api/v1/admin/products', {
          method: 'POST',
          body: JSON.stringify({
            category_id: editing.category_id,
            sku: editing.sku.trim(),
            name: editing.name.trim(),
            slug: editing.slug.trim() || null,
            short_description: editing.short_description.trim(),
            description: editing.description.trim(),
            price_inr: Number(editing.price_inr),
            discount_percent: Number(editing.discount_percent || 0),
            ...(canManageInvestments
              ? { cost_price_inr: Number(editing.cost_price_inr || 0) }
              : {}),
            gst_percent: editing.gst_percent.trim() === '' ? null : Number(editing.gst_percent),
            hsn_code: editing.hsn_code.trim() || null,
            weight_grams: Number(editing.weight_grams),
            ingredients: editing.ingredients.trim(),
            benefits: editing.benefits.trim(),
            usage_instructions: editing.usage_instructions.trim(),
            storage_instructions: editing.storage_instructions.trim(),
            initial_stock: Number(editing.initial_stock),
            low_stock_threshold: Number(editing.low_stock_threshold),
            is_featured: editing.is_featured,
            is_bestseller: editing.is_bestseller,
            is_active: editing.is_active,
            is_placeholder_data: editing.is_placeholder_data,
          }),
        });

        const uploadedImages: ProductDetail['images'] = [];
        let uploadFailures = 0;
        for (let i = 0; i < draftPhotos.length; i++) {
          const fd = new FormData();
          fd.append('file', draftPhotos[i].file);
          if (i === 0) fd.append('is_primary', 'true');
          try {
            const imgRes = await apiFetch<ProductDetail['images'][number]>(
              `/api/v1/admin/products/${created.id}/images`,
              { method: 'POST', body: fd },
            );
            uploadedImages.push(imgRes);
          } catch {
            uploadFailures += 1;
          }
        }
        clearDraftPhotos();
        await loadData();
        if (uploadFailures > 0) {
          showToast(
            `Product created, but ${uploadFailures} photo(s) failed to upload. Retry below.`,
            'error',
          );
          setEditing({ ...editing, id: created.id });
          setEditingImages(uploadedImages);
          return;
        }
        showToast(
          uploadedImages.length > 0
            ? `Product created with ${uploadedImages.length} photo(s)!`
            : 'Product created! You can now add photos and videos.',
          'success',
        );
        setEditing({ ...editing, id: created.id });
        setEditingImages(uploadedImages);
        return;
      }
      setEditing(null);
      await loadData();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Save failed.', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteProduct = async () => {
    if (!deleteTarget) return;
    setBusy(true);
    try {
      await apiFetch(`/api/v1/admin/products/${deleteTarget.id}`, { method: 'DELETE' });
      setDeleteTarget(null);
      showToast('Product deleted.', 'info');
      await loadData();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Cannot delete product.', 'error');
    } finally {
      setBusy(false);
    }
  };

  const createCategoryByName = async (rawName: string): Promise<Category | null> => {
    const trimmed = rawName.trim();
    if (trimmed.length < 2) {
      showToast('Enter a category name (at least 2 characters), e.g. Lip Balm or Herbal Oil.', 'error');
      return null;
    }
    setAddingCategory(true);
    try {
      const created = await apiFetch<Category>('/api/v1/admin/categories', {
        method: 'POST',
        body: JSON.stringify({ name: trimmed }),
      });
      await loadData();
      setEditing((prev) => (prev ? { ...prev, category_id: created.id } : prev));
      showToast(`Category "${created.name}" added.`, 'success');
      return created;
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Could not add category.', 'error');
      return null;
    } finally {
      setAddingCategory(false);
    }
  };

  const handleAddCategory = async (e: React.FormEvent) => {
    e.preventDefault();
    const created = await createCategoryByName(newCategoryName);
    if (created) setNewCategoryName('');
  };

  const handleQuickAddInlineCategory = async () => {
    const created = await createCategoryByName(inlineCategoryName);
    if (created) setInlineCategoryName('');
  };

  const canWrite = hasPermission('products.write');

  return (
    <AdminLayout>
      <SEOHead
        title="Admin — Products"
        description="Manage Karnatik Organics products, categories, pricing, ingredients, and images."
        canonicalPath="/admin/products"
        noIndex
      />

      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold">Product Management</h1>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Manage soaps, lip balms, oils, scrubs, gift boxes, and future items with verified prices, weights, ingredients, and media.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {canWrite && (
            <>
              <form onSubmit={handleAddCategory} className="flex gap-1.5">
                <input
                  type="text"
                  placeholder="New category (e.g. Lip Balm)"
                  value={newCategoryName}
                  onChange={(e) => setNewCategoryName(e.target.value)}
                  className="input-field w-48 py-1.5 text-xs"
                />
                <button
                  type="submit"
                  disabled={addingCategory}
                  className="btn-secondary px-3 py-1.5 text-xs"
                >
                  {addingCategory ? 'Adding...' : 'Add Category'}
                </button>
              </form>
              <button type="button" onClick={startCreate} className="btn-primary text-xs">
                <Plus className="h-4 w-4" />
                Add Product
              </button>
            </>
          )}
        </div>
      </div>

      <div className="card-surface mt-6 overflow-x-auto p-4">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-[var(--border-subtle)] text-xs uppercase text-[var(--text-muted)]">
            <tr>
              <th className="py-2 pr-4">Product</th>
              <th className="py-2 pr-4">SKU</th>
              <th className="py-2 pr-4">Price</th>
              <th className="py-2 pr-4">Stock</th>
              <th className="py-2 pr-4">Status</th>
              <th className="py-2 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border-subtle)]">
            {products.map((p) => (
              <tr key={p.id}>
                <td className="py-3 pr-4">
                  <div className="flex items-center gap-3">
                    <img
                      src={p.primary_image || '/images/products/coconut-radiance.jpg'}
                      alt={p.name}
                      className="h-12 w-12 rounded-lg bg-[var(--bg-subtle)] object-contain p-0.5"
                    />
                    <div>
                      <p className="font-semibold">{p.name}</p>
                      <p className="text-xs text-[var(--text-muted)]">
                        {p.category_name} • {p.weight_grams}g
                        {p.is_placeholder_data ? ' • [Placeholder]' : ''}
                      </p>
                    </div>
                  </div>
                </td>
                <td className="py-3 pr-4 text-xs">{p.sku}</td>
                <td className="py-3 pr-4 font-semibold">{formatInr(p.price_inr)}</td>
                <td className="py-3 pr-4">{p.available_quantity}</td>
                <td className="py-3 pr-4">
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      p.is_active
                        ? 'bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-200'
                        : 'bg-slate-200 text-slate-700'
                    }`}
                  >
                    {p.is_active ? 'Active' : 'Inactive'}
                  </span>
                </td>
                <td className="py-3 text-right">
                  {canWrite && (
                    <div className="inline-flex gap-2">
                      <button
                        type="button"
                        onClick={() => void startEdit(p)}
                        className="btn-secondary px-2.5 py-1 text-xs"
                      >
                        <Pencil className="h-3.5 w-3.5" />
                        Edit
                      </button>
                      <button
                        type="button"
                        onClick={() => setDeleteTarget(p)}
                        className="btn-secondary px-2.5 py-1 text-xs text-[var(--status-danger)]"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Delete
                      </button>
                    </div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Customer Reviews Moderation */}
      <div className="card-surface mt-8 p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-xl font-bold">Customer Product Reviews Moderation</h2>
          <span className="text-xs text-[var(--text-muted)]">{reviews.length} total review(s)</span>
        </div>
        {reviews.length === 0 ? (
          <p className="mt-3 text-sm text-[var(--text-muted)]">
            No customer product reviews have been submitted yet.
          </p>
        ) : (
          <div className="mt-4 space-y-3">
            {reviews.map((rev) => (
              <div
                key={rev.id}
                className="flex flex-wrap items-start justify-between gap-4 rounded-xl border border-[var(--border-subtle)] p-4 text-sm"
              >
                <div>
                  <p className="font-semibold">
                    {rev.product_name} — {rev.reviewer_name} ({rev.rating}/5)
                  </p>
                  {rev.title && <p className="mt-0.5 text-xs font-semibold">{rev.title}</p>}
                  <p className="mt-1 text-xs text-[var(--text-muted)]">{rev.comment}</p>
                </div>
                {canWrite && (
                  <button
                    type="button"
                    onClick={() => void handleToggleReviewApproval(rev)}
                    className="btn-secondary px-3 py-1.5 text-xs"
                  >
                    {rev.is_approved ? 'Hide Review' : 'Approve Review'}
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {editing && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
        >
          <div className="card-surface max-h-[90dvh] w-full max-w-3xl overflow-y-auto p-6">
            <div className="flex items-center justify-between">
              <h2 className="text-2xl font-bold">
                {editing.id ? `Edit ${editing.name}` : 'Create Product'}
              </h2>
              <button
                type="button"
                onClick={() => setEditing(null)}
                className="btn-secondary px-3 py-1 text-xs"
              >
                Close
              </button>
            </div>

            {editing.id ? (
              <ProductMediaManager
                productId={editing.id}
                images={editingImages}
                onImagesChange={async (next) => {
                  setEditingImages(next);
                  await loadData();
                }}
              />
            ) : (
              <div className="mt-4 rounded-xl border border-dashed border-[var(--border-subtle)] bg-[var(--bg-subtle)]/30 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="text-xs font-bold uppercase text-[var(--text-muted)]">
                      Product Photos ({draftPhotos.length}/20 — optional now, auto-converted to WebP)
                    </p>
                    <p className="text-[11px] text-[var(--text-muted)]">
                      First photo becomes the main image. You can add videos right after creating the product.
                    </p>
                  </div>
                  <label className="btn-secondary cursor-pointer px-3 py-1.5 text-xs">
                    <ImagePlus className="h-4 w-4" aria-hidden="true" />
                    Choose Photos
                    <input
                      type="file"
                      multiple
                      accept=".jpg,.jpeg,.png,.webp,.heic,.heif,image/jpeg,image/png,image/webp,image/heic,image/heif"
                      onChange={handleSelectDraftPhotos}
                      className="hidden"
                    />
                  </label>
                </div>
                {draftPhotos.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-2.5">
                    {draftPhotos.map((item, idx) => (
                      <div
                        key={`${item.file.name}-${idx}`}
                        className="relative h-20 w-20 overflow-hidden rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)]"
                      >
                        <img
                          src={item.previewUrl}
                          alt={item.file.name}
                          className="h-full w-full object-contain"
                        />
                        {idx === 0 && (
                          <span className="absolute bottom-0 left-0 right-0 bg-black/70 text-center text-[9px] font-bold text-white">
                            MAIN
                          </span>
                        )}
                        <button
                          type="button"
                          onClick={() => handleRemoveDraftPhoto(idx)}
                          aria-label={`Remove ${item.file.name}`}
                          className="absolute right-0.5 top-0.5 rounded-full bg-black/65 p-0.5 text-white hover:bg-black"
                        >
                          <X className="h-3 w-3" />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            <form onSubmit={handleSave} className="mt-5 grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold">Category</label>
                <select
                  required
                  value={editing.category_id}
                  onChange={(e) => setEditing({ ...editing, category_id: e.target.value })}
                  className="input-field mt-1"
                >
                  <option value="" disabled>
                    Select category...
                  </option>
                  {categories.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
                <div className="mt-1.5 flex gap-1.5">
                  <input
                    type="text"
                    placeholder="Or create category (e.g. Lip Balm)"
                    value={inlineCategoryName}
                    onChange={(e) => setInlineCategoryName(e.target.value)}
                    className="input-field py-1 text-[11px]"
                  />
                  <button
                    type="button"
                    disabled={addingCategory}
                    onClick={() => void handleQuickAddInlineCategory()}
                    className="btn-secondary shrink-0 px-2.5 py-1 text-[11px]"
                  >
                    + Add
                  </button>
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold">SKU</label>
                <input
                  type="text"
                  required
                  value={editing.sku}
                  onChange={(e) => setEditing({ ...editing, sku: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">Product Name</label>
                <input
                  type="text"
                  required
                  value={editing.name}
                  onChange={(e) => setEditing({ ...editing, name: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">URL Slug (Optional)</label>
                <input
                  type="text"
                  value={editing.slug}
                  onChange={(e) => setEditing({ ...editing, slug: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">Price (INR)</label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  required
                  value={editing.price_inr}
                  onChange={(e) => setEditing({ ...editing, price_inr: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">Net Weight / Size (g or ml)</label>
                <input
                  type="number"
                  min="1"
                  required
                  value={editing.weight_grams}
                  onChange={(e) => setEditing({ ...editing, weight_grams: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">Product Discount (%)</label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  max="90"
                  value={editing.discount_percent}
                  onChange={(e) => setEditing({ ...editing, discount_percent: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              {canManageInvestments && (
                <div>
                  <label className="block text-xs font-semibold">
                    Production Cost Price (INR, Super Admin Only)
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    value={editing.cost_price_inr}
                    onChange={(e) => setEditing({ ...editing, cost_price_inr: e.target.value })}
                    className="input-field mt-1"
                  />
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold">
                  GST Rate (%) — Optional (blank uses store default)
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  max="28"
                  placeholder="e.g. 18"
                  value={editing.gst_percent}
                  onChange={(e) => setEditing({ ...editing, gst_percent: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">HSN Code (Optional)</label>
                <input
                  type="text"
                  maxLength={20}
                  placeholder="e.g. 3401"
                  value={editing.hsn_code}
                  onChange={(e) => setEditing({ ...editing, hsn_code: e.target.value })}
                  className="input-field mt-1 font-mono text-xs"
                />
              </div>

              {!editing.id && (
                <>
                  <div>
                    <label className="block text-xs font-semibold">Initial Stock</label>
                    <input
                      type="number"
                      min="0"
                      value={editing.initial_stock}
                      onChange={(e) => setEditing({ ...editing, initial_stock: e.target.value })}
                      className="input-field mt-1"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold">Low Stock Threshold</label>
                    <input
                      type="number"
                      min="0"
                      value={editing.low_stock_threshold}
                      onChange={(e) =>
                        setEditing({ ...editing, low_stock_threshold: e.target.value })
                      }
                      className="input-field mt-1"
                    />
                  </div>
                </>
              )}

              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold">Short Description</label>
                <input
                  type="text"
                  required
                  minLength={5}
                  value={editing.short_description}
                  onChange={(e) => setEditing({ ...editing, short_description: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold">Full Description</label>
                <textarea
                  rows={3}
                  required
                  minLength={10}
                  value={editing.description}
                  onChange={(e) => setEditing({ ...editing, description: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold">Verified Ingredients</label>
                <textarea
                  rows={2}
                  required
                  value={editing.ingredients}
                  onChange={(e) => setEditing({ ...editing, ingredients: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold">Verified Benefits</label>
                <textarea
                  rows={2}
                  required
                  value={editing.benefits}
                  onChange={(e) => setEditing({ ...editing, benefits: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">Usage Instructions</label>
                <textarea
                  rows={2}
                  required
                  value={editing.usage_instructions}
                  onChange={(e) => setEditing({ ...editing, usage_instructions: e.target.value })}
                  className="input-field mt-1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">Storage Instructions</label>
                <textarea
                  rows={2}
                  required
                  value={editing.storage_instructions}
                  onChange={(e) => setEditing({ ...editing, storage_instructions: e.target.value })}
                  className="input-field mt-1"
                />
              </div>

              <div className="sm:col-span-2 flex flex-wrap gap-5 text-xs">
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={editing.is_active}
                    onChange={(e) => setEditing({ ...editing, is_active: e.target.checked })}
                  />
                  Active in Storefront
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={editing.is_featured}
                    onChange={(e) => setEditing({ ...editing, is_featured: e.target.checked })}
                  />
                  Featured
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={editing.is_bestseller}
                    onChange={(e) => setEditing({ ...editing, is_bestseller: e.target.checked })}
                  />
                  Best-Seller
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={editing.is_placeholder_data}
                    onChange={(e) =>
                      setEditing({ ...editing, is_placeholder_data: e.target.checked })
                    }
                  />
                  Mark as Sample Placeholder
                </label>
              </div>

              <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => {
                    clearDraftPhotos();
                    setEditing(null);
                  }}
                  className="btn-secondary"
                >
                  Cancel
                </button>
                <button type="submit" disabled={busy} className="btn-primary">
                  {busy
                    ? 'Saving...'
                    : editing.id
                      ? 'Save Changes'
                      : draftPhotos.length > 0
                        ? `Create Product & Upload ${draftPhotos.length} Photo(s)`
                        : 'Create Product'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title="Delete Product?"
        message={`Permanently delete ${deleteTarget?.name}? Products already tied to customer orders cannot be deleted—deactivate them instead.`}
        confirmLabel="Delete Product"
        danger
        loading={busy}
        onConfirm={() => void handleDeleteProduct()}
        onCancel={() => setDeleteTarget(null)}
      />
    </AdminLayout>
  );
}
