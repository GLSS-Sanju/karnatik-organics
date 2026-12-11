import React, { useEffect, useState } from 'react';
import { ImagePlus, Pencil, Plus, Star, Trash2 } from 'lucide-react';
import { apiFetch, formatInr } from '../api/client';
import { ConfirmModal } from '../components/ConfirmModal';
import { SEOHead } from '../components/SEOHead';
import { useAdminAuth } from '../context/AdminAuthContext';
import { useToast } from '../context/ToastContext';
import type { AdminReviewItem, Category, ProductDetail, ProductSummary } from '../types';
import { AdminLayout } from './AdminLayout';

interface ProductFormState {
  id?: string;
  category_id: string;
  sku: string;
  name: string;
  slug: string;
  short_description: string;
  description: string;
  price_inr: string;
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

  const [products, setProducts] = useState<ProductSummary[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [reviews, setReviews] = useState<AdminReviewItem[]>([]);
  const [editing, setEditing] = useState<ProductFormState | null>(null);
  const [editingImages, setEditingImages] = useState<ProductDetail['images']>([]);
  const [deleteTarget, setDeleteTarget] = useState<ProductSummary | null>(null);
  const [newCategoryName, setNewCategoryName] = useState('');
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

  const startCreate = () => {
    setEditingImages([]);
    setEditing({
      category_id: categories[0]?.id || '',
      sku: '',
      name: '',
      slug: '',
      short_description: '',
      description: '',
      price_inr: '199.00',
      weight_grams: '100',
      ingredients: '',
      benefits: '',
      usage_instructions: 'Lather gently with water and rinse.',
      storage_instructions: 'Keep on a dry, well-drained soap dish.',
      initial_stock: '10',
      low_stock_threshold: '5',
      is_featured: false,
      is_bestseller: false,
      is_active: true,
      is_placeholder_data: false,
    });
  };

  const startEdit = async (prod: ProductSummary) => {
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
        await apiFetch('/api/v1/admin/products', {
          method: 'POST',
          body: JSON.stringify({
            category_id: editing.category_id,
            sku: editing.sku.trim(),
            name: editing.name.trim(),
            slug: editing.slug.trim() || null,
            short_description: editing.short_description.trim(),
            description: editing.description.trim(),
            price_inr: Number(editing.price_inr),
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
        showToast('Product created.', 'success');
      }
      setEditing(null);
      await loadData();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Save failed.', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleImageUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !editing?.id) return;
    const formData = new FormData();
    formData.append('file', file);
    formData.append('alt_text', `${editing.name} product photograph`);
    formData.append('is_primary', String(editingImages.length === 0));
    try {
      await apiFetch(`/api/v1/admin/products/${editing.id}/images`, {
        method: 'POST',
        body: formData,
      });
      const detail = await apiFetch<ProductDetail>(`/api/v1/admin/products/${editing.id}`);
      setEditingImages(detail.images);
      await loadData();
      showToast('Image uploaded and verified.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Image upload rejected.', 'error');
    } finally {
      e.target.value = '';
    }
  };

  const handleDeleteImage = async (imgId: string) => {
    if (!editing?.id) return;
    await apiFetch(`/api/v1/admin/products/${editing.id}/images/${imgId}`, {
      method: 'DELETE',
    });
    const detail = await apiFetch<ProductDetail>(`/api/v1/admin/products/${editing.id}`);
    setEditingImages(detail.images);
    await loadData();
  };

  const handleSetPrimaryImage = async (imgId: string) => {
    if (!editing?.id) return;
    const imgs = await apiFetch<ProductDetail['images']>(
      `/api/v1/admin/products/${editing.id}/images/reorder`,
      {
        method: 'PATCH',
        body: JSON.stringify({
          image_ids: editingImages.map((i) => i.id),
          primary_image_id: imgId,
        }),
      }
    );
    setEditingImages(imgs);
    await loadData();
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

  const handleAddCategory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCategoryName.trim()) return;
    try {
      await apiFetch('/api/v1/admin/categories', {
        method: 'POST',
        body: JSON.stringify({ name: newCategoryName.trim() }),
      });
      setNewCategoryName('');
      await loadData();
      showToast('Category added.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Could not add category.', 'error');
    }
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
            Enter verified prices, weights, ingredients, benefits, and upload genuine soap photos.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {canWrite && (
            <>
              <form onSubmit={handleAddCategory} className="flex gap-1.5">
                <input
                  type="text"
                  placeholder="New category..."
                  value={newCategoryName}
                  onChange={(e) => setNewCategoryName(e.target.value)}
                  className="input-field w-40 py-1.5 text-xs"
                />
                <button type="submit" className="btn-secondary px-3 py-1.5 text-xs">
                  Add Category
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
                        ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200'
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
          <div className="card-surface max-h-[90vh] w-full max-w-3xl overflow-y-auto p-6">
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

            {editing.id && (
              <div className="mt-4 rounded-xl border border-[var(--border-subtle)] p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-bold uppercase text-[var(--text-muted)]">
                    Product Photographs (JPG, PNG, WEBP up to 5 MB)
                  </span>
                  <label className="btn-secondary cursor-pointer px-3 py-1.5 text-xs">
                    <ImagePlus className="h-4 w-4" />
                    Upload Photo
                    <input
                      type="file"
                      accept=".jpg,.jpeg,.png,.webp"
                      onChange={(e) => void handleImageUpload(e)}
                      className="hidden"
                    />
                  </label>
                </div>
                <div className="mt-3 flex flex-wrap gap-3">
                  {editingImages.map((img) => (
                    <div
                      key={img.id}
                      className="relative w-28 overflow-hidden rounded-xl border border-[var(--border-subtle)] p-1.5"
                    >
                      <img
                        src={img.file_path}
                        alt={img.alt_text}
                        className="h-20 w-full rounded object-cover"
                      />
                      <div className="mt-1 flex items-center justify-between">
                        <button
                          type="button"
                          title="Set as primary image"
                          onClick={() => void handleSetPrimaryImage(img.id)}
                          className={`text-xs ${
                            img.is_primary ? 'font-bold text-amber-600' : 'text-[var(--text-muted)]'
                          }`}
                        >
                          <Star className="h-3.5 w-3.5 inline" />
                        </button>
                        <button
                          type="button"
                          title="Delete image"
                          onClick={() => void handleDeleteImage(img.id)}
                          className="text-xs text-[var(--status-danger)]"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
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
                  {categories.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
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
                <label className="block text-xs font-semibold">Weight (Grams)</label>
                <input
                  type="number"
                  min="1"
                  required
                  value={editing.weight_grams}
                  onChange={(e) => setEditing({ ...editing, weight_grams: e.target.value })}
                  className="input-field mt-1"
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
                <button type="button" onClick={() => setEditing(null)} className="btn-secondary">
                  Cancel
                </button>
                <button type="submit" disabled={busy} className="btn-primary">
                  {busy ? 'Saving...' : 'Save Product'}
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
