export interface PublicStoreInfo {
  business_name: string;
  business_email: string;
  business_phone: string;
  whatsapp_number: string;
  business_address: string;
  shipping_fee_inr: string;
  free_shipping_threshold_inr: string;
  cod_enabled: boolean;
  upi_manual_enabled: boolean;
  upi_vpa: string;
  upi_payee_name: string;
  newsletter_enabled: boolean;
  google_maps_embed_url: string;
  payment_gateway_enabled: boolean;
}

export interface Category {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  is_active: boolean;
}

export interface ProductImage {
  id: string;
  file_path: string;
  alt_text: string;
  display_order: number;
  is_primary: boolean;
}

export interface ProductReview {
  id: string;
  reviewer_name: string;
  rating: number;
  title: string | null;
  comment: string;
  created_at: string;
}

export interface ProductSummary {
  id: string;
  sku: string;
  name: string;
  slug: string;
  short_description: string;
  price_inr: string;
  weight_grams: number;
  category_id: string;
  category_name: string;
  is_featured: boolean;
  is_bestseller: boolean;
  is_active: boolean;
  is_placeholder_data: boolean;
  available_quantity: number;
  stock_status: 'in_stock' | 'low_stock' | 'out_of_stock' | string;
  primary_image: string | null;
  ingredients: string;
  created_at: string;
  updated_at: string;
}

export interface ProductDetail extends ProductSummary {
  description: string;
  benefits: string;
  usage_instructions: string;
  storage_instructions: string;
  images: ProductImage[];
  average_rating: number | null;
  review_count: number;
  reviews: ProductReview[];
}

export interface CustomerUser {
  id: string;
  email: string;
  full_name: string;
  mobile_number: string;
  is_active: boolean;
  created_at: string;
}

export interface AdminUser {
  id: string;
  email: string;
  display_name: string;
  role: string;
  permissions: string[];
  totp_enabled: boolean;
}

export interface Address {
  id: string;
  recipient_name: string;
  mobile_number: string;
  address_line1: string;
  address_line2: string | null;
  landmark: string | null;
  city: string;
  state: string;
  postal_code: string;
  is_default: boolean;
  created_at: string;
}

export interface CartItem {
  product_id: string;
  slug: string;
  name: string;
  weight_grams: number;
  unit_price_inr: string;
  quantity: number;
  line_total_inr: string;
  available_quantity: number;
  stock_status: string;
  primary_image: string | null;
}

export interface Cart {
  items: CartItem[];
  item_count: number;
  subtotal_inr: string;
  shipping_charge_inr: string;
  free_shipping_threshold_inr: string;
  total_inr: string;
}

export interface OrderItem {
  id: string;
  product_id: string;
  product_name_snapshot: string;
  weight_grams_snapshot: number;
  unit_price_inr: string;
  quantity: number;
  line_total_inr: string;
}

export interface PaymentRecord {
  id: string;
  method: string;
  amount_inr: string;
  status: string;
  reference_id: string | null;
  verified_at: string | null;
  created_at: string;
}

export interface OrderStatusHistory {
  id: string;
  status: string;
  note: string | null;
  created_at: string;
}

export interface OrderSummary {
  id: string;
  order_number: string;
  customer_name_snapshot: string;
  customer_email_snapshot: string;
  customer_mobile_snapshot: string;
  subtotal_inr: string;
  shipping_charge_inr: string;
  total_inr: string;
  status: string;
  payment_method: string;
  payment_status: string;
  item_count: number;
  created_at: string;
  updated_at: string;
}

export interface OrderDetail extends OrderSummary {
  shipping_address_snapshot: {
    recipient_name: string;
    mobile_number: string;
    address_line1: string;
    address_line2?: string | null;
    landmark?: string | null;
    city: string;
    state: string;
    postal_code: string;
  };
  customer_notes: string | null;
  cancelled_reason: string | null;
  items: OrderItem[];
  payments: PaymentRecord[];
  status_history: OrderStatusHistory[];
}

export interface AdminCustomerSummary {
  id: string;
  full_name: string;
  email: string;
  mobile_number: string;
  is_active: boolean;
  created_at: string;
  total_orders: number;
  total_spent_inr: string;
}

export interface AdminCustomerDetail extends AdminCustomerSummary {
  orders: OrderSummary[];
}

export interface InventoryItem {
  product_id: string;
  sku: string;
  product_name: string;
  available_quantity: number;
  low_stock_threshold: number;
  stock_status: string;
  is_active: boolean;
  updated_at: string;
}

export interface InventoryTransaction {
  id: string;
  product_id: string;
  product_name: string;
  quantity_delta: number;
  quantity_after: number;
  reason: string;
  reference_order_id: string | null;
  note: string | null;
  created_at: string;
}

export interface DashboardData {
  total_customers: number;
  total_orders: number;
  total_products: number;
  total_revenue_inr: string;
  pending_orders: number;
  completed_orders: number;
  cancelled_orders: number;
  low_stock_count: number;
  low_stock_products: Array<{
    product_id: string;
    sku: string;
    name: string;
    available_quantity: number;
    low_stock_threshold: number;
    stock_status: string;
  }>;
  recent_orders: OrderSummary[];
  sales_overview: Array<{
    period: string;
    orders_count: number;
    revenue_inr: string;
  }>;
}

export interface SalesReport {
  period_type: string;
  total_orders: number;
  total_revenue_inr: string;
  status_breakdown: Record<string, number>;
  time_series: Array<{
    period: string;
    orders_count: number;
    revenue_inr: string;
  }>;
  product_sales: Array<{
    product_id: string;
    product_name: string;
    units_sold: number;
    revenue_inr: string;
  }>;
  best_selling_products: Array<{
    product_id: string;
    product_name: string;
    units_sold: number;
    revenue_inr: string;
  }>;
}

export interface AuditLogEntry {
  id: string;
  actor_user_id: string | null;
  actor_role: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  details: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
}

export interface ContactMessageItem {
  id: string;
  name: string;
  email: string;
  phone: string | null;
  subject: string;
  message: string;
  status: string;
  created_at: string;
}

export interface AdminReviewItem {
  id: string;
  product_id: string;
  product_name: string;
  reviewer_name: string;
  rating: number;
  title: string | null;
  comment: string;
  is_approved: boolean;
  created_at: string;
}
