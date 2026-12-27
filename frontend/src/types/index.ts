export interface PublicStoreInfo {
  business_name: string;
  tagline?: string;
  logo_url?: string | null;
  previous_logo_url?: string | null;
  favicon_url?: string | null;
  og_image_url?: string | null;
  brand_primary_hex?: string;
  brand_hover_hex?: string;
  branding_version?: number;
  gst_enabled?: boolean;
  gstin?: string;
  business_state?: string;
  default_gst_percent?: string;
  gst_price_mode?: 'inclusive' | 'exclusive' | string;
  invoice_prefix?: string;
  our_story_heading?: string | null;
  our_story_body?: string | null;
  our_story_mission?: string | null;
  our_story_vision?: string | null;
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
  reservation_hold_minutes?: number;
  crm_reminder_min_days?: number;
  crm_reminder_max_days?: number;
  ntfy_topic_url?: string;
  promo_banner_enabled?: boolean;
  promo_banner_text?: string;
  promo_offer_percent?: string;
  promo_offer_code?: string;
  promo_starts_at?: string | null;
  promo_ends_at?: string | null;
  promo_offer_live?: boolean;
  support_hours?: string;
  support_notes?: string;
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

export type ProductVideoLabel = 'features' | 'packaging' | 'how_its_made';

export interface ProductVideo {
  id: string;
  product_id: string;
  title: string;
  label: ProductVideoLabel | string;
  webm_path: string | null;
  mp4_path: string | null;
  poster_path: string | null;
  custom_poster?: boolean;
  duration_seconds: number | null;
  processing_status: VideoProcessingStatus;
  processing_error?: string | null;
  display_order: number;
  created_at?: string;
  updated_at?: string;
}

export interface ProductReview {
  id: string;
  reviewer_name: string;
  rating: number;
  title: string | null;
  comment: string;
  verified_purchase?: boolean;
  created_at: string;
}

export interface ProductSummary {
  id: string;
  sku: string;
  name: string;
  slug: string;
  short_description: string;
  price_inr: string;
  discount_percent?: string;
  effective_price_inr?: string;
  cost_price_inr?: string | null;
  gst_percent?: string | null;
  hsn_code?: string | null;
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
  videos?: ProductVideo[];
  average_rating: number | null;
  review_count: number;
  reviews: ProductReview[];
}

export interface CustomerUser {
  id: string;
  email: string;
  full_name: string;
  username?: string | null;
  mobile_number: string;
  is_active: boolean;
  created_at: string;
}

export interface AdminUser {
  id: string;
  email: string;
  username?: string | null;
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
  original_unit_price_inr?: string;
  discount_percent?: string;
  unit_price_inr: string;
  quantity: number;
  line_total_inr: string;
  available_quantity: number;
  effective_available_quantity?: number;
  reserved_by_others?: number;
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
  gst_enabled?: boolean;
  gst_price_mode?: string;
  taxable_value_inr?: string;
  cgst_inr?: string;
  sgst_inr?: string;
  igst_inr?: string;
  total_gst_inr?: string;
  active_hold_expires_at?: string | null;
}

export interface OrderItem {
  id: string;
  product_id: string;
  product_name_snapshot: string;
  weight_grams_snapshot: number;
  original_unit_price_inr?: string | null;
  unit_price_inr: string;
  quantity: number;
  line_total_inr: string;
  hsn_code_snapshot?: string | null;
  gst_percent_snapshot?: string;
  taxable_value_inr?: string;
  gst_amount_inr?: string;
  cgst_inr?: string;
  sgst_inr?: string;
  igst_inr?: string;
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
  location?: string | null;
  created_at: string;
}

export interface OrderSummary {
  id: string;
  order_number: string;
  customer_name_snapshot: string;
  customer_email_snapshot: string;
  customer_mobile_snapshot: string;
  subtotal_inr: string;
  discount_inr?: string;
  coupon_code?: string | null;
  coupon_discount_percent?: string | null;
  shipping_charge_inr: string;
  total_inr: string;
  invoice_number?: string | null;
  gst_enabled_snapshot?: boolean;
  gstin_snapshot?: string;
  gst_price_mode_snapshot?: string;
  gst_place_of_supply?: string;
  taxable_value_inr?: string;
  cgst_inr?: string;
  sgst_inr?: string;
  igst_inr?: string;
  total_gst_inr?: string;
  razorpay_order_id?: string | null;
  razorpay_payment_id?: string | null;
  razorpay_refund_id?: string | null;
  shiprocket_order_id?: string | null;
  shiprocket_shipment_id?: string | null;
  shiprocket_awb_code?: string | null;
  shiprocket_courier_name?: string | null;
  shiprocket_tracking_status?: string | null;
  shiprocket_tracking_url?: string | null;
  status: string;
  tracking_stage?: string | null;
  tracking_location?: string | null;
  expected_delivery_date?: string | null;
  confirmed_at?: string | null;
  delivered_at?: string | null;
  gps_verified?: boolean;
  assigned_delivery_user_id?: string | null;
  delivery_otp_ready?: boolean;
  delivery_otp_verified_at?: string | null;
  delivery_override_reason?: string | null;
  customer_delivery_otp?: string | null;
  payment_method: string;
  payment_status: string;
  item_count: number;
  can_cancel?: boolean;
  cancel_locked_reason?: string | null;
  cancel_window_expires_at?: string | null;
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
  gps_latitude?: string | null;
  gps_longitude?: string | null;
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
  confirmed_orders?: number;
  gross_sales_inr?: string;
  total_discounts_inr?: string;
  total_cost_inr?: string;
  shipping_collected_inr?: string;
  net_profit_inr?: string;
  net_loss_inr?: string;
  total_invested_inr?: string;
  inventory_cost_value_inr?: string;
  investment_net_balance_inr?: string;
  unread_notifications_count?: number;
  due_crm_count?: number;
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

export interface AdminNotification {
  id: string;
  order_id: string | null;
  notification_type: string;
  title: string;
  message: string;
  customer_name: string | null;
  customer_mobile: string | null;
  soap_count: number;
  items_summary: string | null;
  is_read: boolean;
  created_at: string;
  read_at: string | null;
}

export interface CustomerNotification {
  id: string;
  order_id: string | null;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export interface CrmFollowupItem {
  id: string;
  order_id: string;
  user_id: string;
  customer_name: string;
  customer_mobile: string;
  soaps_summary: string;
  total_soaps: number;
  reminder_1_due_at: string;
  reminder_2_due_at: string;
  reminder_1_notified_at: string | null;
  reminder_2_notified_at: string | null;
  status: 'pending' | 'contacted' | 'completed' | 'dismissed' | string;
  admin_notes: string | null;
  last_contacted_at: string | null;
  created_at: string;
  is_due_now: boolean;
}

export interface CouponItem {
  id: string;
  code: string;
  description: string;
  discount_mode: 'fixed' | 'lucky_range' | string;
  discount_percent: string;
  lucky_min_percent: string;
  lucky_max_percent: string;
  min_order_inr: string;
  max_redemptions: number | null;
  redemptions_count: number;
  slots_remaining: number | null;
  single_use_per_user: boolean;
  is_promoted: boolean;
  is_active: boolean;
  valid_from: string;
  valid_until: string | null;
  created_at: string;
}

export interface PromotedOffer {
  id: string;
  description: string;
  discount_mode: 'fixed' | 'lucky_range' | string;
  discount_percent: string;
  lucky_min_percent: string;
  lucky_max_percent: string;
  min_order_inr: string;
  slots_remaining: number | null;
  single_use_per_user: boolean;
  valid_until: string | null;
}

export interface AdminAccountItem {
  id: string;
  email: string;
  username: string | null;
  display_name: string;
  role: string;
  is_active: boolean;
  totp_enabled: boolean;
  custom_permissions?: string[] | null;
  effective_permissions?: string[];
  last_login_at: string | null;
  created_at: string;
}

export interface IngredientEntry {
  id: string;
  title: string;
  subtitle: string | null;
  description: string;
  benefits: string | null;
  product_id: string | null;
  display_order: number;
  is_active: boolean;
}

export interface ProductIngredientItem {
  id: string;
  name: string;
  slug: string;
  weight_grams: number;
  ingredients: string;
  benefits: string;
  is_placeholder_data: boolean;
}

export interface StorySection {
  id: string;
  title: string;
  tag: string | null;
  body: string;
  display_order: number;
  is_active: boolean;
}

export interface WishlistItem {
  product: ProductSummary;
  added_at: string;
}

export interface CustomerPaymentPref {
  preferred_method: 'cod' | 'upi_manual' | string;
  saved_upi_vpa: string | null;
  updated_at: string | null;
}

export interface ReservationHold {
  hold_minutes: number;
  expires_at: string;
  reserved_items: Array<{ product_id: string; product_name: string; quantity: number }>;
}

export interface CouponValidationResult {
  code: string;
  description: string;
  discount_mode: string;
  applied_percent: string;
  discount_inr: string;
  subtotal_inr: string;
  shipping_charge_inr: string;
  total_inr: string;
  slots_remaining: number | null;
}

export interface LocationVerifyResult {
  serviceable: boolean;
  gps_verified: boolean;
  region_label: string;
  message: string;
  match_status?: 'matched' | 'partial' | 'mismatch' | 'pin_only' | string;
  can_confirm?: boolean;
  pin_match?: boolean | null;
  city_match?: boolean | null;
  road_area_match?: boolean | null;
  similarity_score?: number;
  map_source?: 'openstreetmap' | 'zone_fallback' | 'pin_only' | string;
  map_address?: string | null;
  map_road?: string | null;
  map_city?: string | null;
  map_postal_code?: string | null;
  match_reasons?: string[];
  google_maps_url?: string | null;
  google_maps_embed_url?: string | null;
}

export interface DeliveryAgent {
  id: string;
  display_name: string;
  username: string | null;
  role: string;
}

export interface InvestmentEntry {
  id: string;
  title: string;
  category: 'raw_materials' | 'packaging' | 'equipment' | 'marketing' | 'operations' | 'other';
  amount_inr: string;
  notes: string | null;
  invested_at: string;
  created_at: string;
}

export interface InvestmentSummary {
  total_invested_inr: string;
  total_sales_inr: string;
  gross_sales_inr: string;
  cogs_sold_inr: string;
  inventory_cost_value_inr: string;
  net_profit_inr: string;
  net_loss_inr: string;
  investment_net_balance_inr: string;
  entries: InvestmentEntry[];
}

export interface DataResetResult {
  scope: 'orders_and_logs' | 'customers_and_orders' | 'full_factory_wipe';
  deleted_counts: Record<string, number>;
  message: string;
}

export interface HomepageSettings {
  home_banners_enabled: boolean;
  home_banner_autoplay_seconds: number;
  home_banner_show_arrows: boolean;
  home_banner_show_dots: boolean;
  home_ticker_enabled: boolean;
  home_ticker_direction: 'rtl' | 'ltr' | string;
  home_ticker_speed_seconds: number;
  home_ticker_separator: string;
  home_videos_enabled: boolean;
  home_video_visible_count: number;
  home_video_autoplay_seconds: number;
}

export interface HomeBannerItem {
  id: string;
  title: string;
  heading: string | null;
  subtext: string | null;
  button_label: string | null;
  button_link: string | null;
  desktop_image_path: string;
  mobile_image_path: string | null;
  alt_text: string;
  display_order: number;
  is_active?: boolean;
  starts_at?: string | null;
  ends_at?: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface PublicBannersPayload {
  enabled: boolean;
  autoplay_seconds: number;
  show_arrows: boolean;
  show_dots: boolean;
  items: HomeBannerItem[];
}

export type TickerItemType = 'text' | 'product' | 'offer' | 'coupon';

export interface TickerAdminItem {
  id: string;
  item_type: TickerItemType;
  label: string;
  link_url: string | null;
  product_id: string | null;
  product_name: string | null;
  product_slug: string | null;
  coupon_id: string | null;
  coupon_code: string | null;
  coupon_active_public: boolean | null;
  display_order: number;
  is_active: boolean;
  starts_at: string | null;
  ends_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PublicTickerItem {
  id: string;
  item_type: TickerItemType;
  text: string;
  link_url: string | null;
  coupon_code: string | null;
  discount_label: string | null;
}

export interface PublicTickerPayload {
  enabled: boolean;
  direction: 'rtl' | 'ltr' | string;
  speed_seconds: number;
  separator: string;
  items: PublicTickerItem[];
}

export type VideoProcessingStatus = 'uploading' | 'converting' | 'ready' | 'failed';

export interface HomeVideoItem {
  id: string;
  title: string;
  product_id: string | null;
  product_name: string | null;
  product_slug: string | null;
  product_price_inr: string | null;
  webm_path: string | null;
  mp4_path: string | null;
  poster_path: string | null;
  custom_poster?: boolean;
  duration_seconds: number | null;
  processing_status?: VideoProcessingStatus;
  processing_error?: string | null;
  display_order: number;
  is_active?: boolean;
  created_at?: string;
  updated_at?: string;
}

export interface PublicVideosPayload {
  enabled: boolean;
  visible_count: number;
  autoplay_seconds: number;
  items: HomeVideoItem[];
}

export interface HomepagePickerOptions {
  products: Array<{ id: string; name: string; slug: string; price_inr: string }>;
  coupons: Array<{ id: string; code: string; description: string; is_live: boolean }>;
}

export type FestivalEffectType =
  | 'none'
  | 'snow'
  | 'diyas_sparkles'
  | 'petals'
  | 'colors_holi'
  | 'sugarcane_kolam'
  | 'kites'
  | 'tricolor'
  | 'crescents_stars'
  | 'lanterns';

export type FestivalEffectIntensity = 'low' | 'medium' | 'high';

export type FestivalCornerArtType =
  | 'none'
  | 'kolam'
  | 'diya'
  | 'holly'
  | 'tricolor_ribbon'
  | 'marigold'
  | 'crescent'
  | 'lotus'
  | 'sugarcane'
  | 'bell';

export interface PublicFestivalTheme {
  id: string;
  slug: string;
  name: string;
  greeting_text: string;
  primary_color: string;
  accent_color: string;
  surface_tint: string;
  banner_bg_color: string;
  banner_text_color: string;
  effect_type: FestivalEffectType;
  effect_intensity: FestivalEffectIntensity;
  snow_pile_enabled: boolean;
  corner_art: FestivalCornerArtType;
  banner_image_path: string | null;
  offer_label: string | null;
  offer_link: string | null;
}

export interface AdminFestivalTheme extends PublicFestivalTheme {
  starts_at: string | null;
  ends_at: string | null;
  is_active: boolean;
  priority: number;
  is_builtin: boolean;
  is_live_now: boolean;
  created_at: string;
  updated_at: string;
}

export type PageBlockType =
  | 'banner_slider'
  | 'heading_text'
  | 'image'
  | 'video'
  | 'product_grid'
  | 'offer_strip'
  | 'scrolling_strip'
  | 'faq'
  | 'contact_form';

export interface PageBlockData {
  id: string;
  type: PageBlockType;
  [key: string]: unknown;
}

export interface CustomPageAdminItem {
  id: string;
  title: string;
  slug: string;
  status: 'draft' | 'published';
  show_in_menu: boolean;
  menu_label: string | null;
  menu_order: number;
  seo_title: string | null;
  seo_description: string | null;
  blocks: PageBlockData[];
  has_unpublished_changes: boolean;
  published_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PublicPageMenuItem {
  slug: string;
  label: string;
  menu_order: number;
}

export interface PublicCustomPage {
  slug: string;
  title: string;
  seo_title: string;
  seo_description: string;
  blocks: PageBlockData[];
  published_at: string | null;
  is_preview?: boolean;
}

export type SpinPrizeType = 'percent_off' | 'free_item' | 'better_luck';

export interface SpinWheelSlicePublic {
  id: string;
  label: string;
  prize_type: SpinPrizeType;
  color_hex: string;
  display_order: number;
}

export interface SpinWheelSliceAdmin extends SpinWheelSlicePublic {
  discount_percent: string;
  reward_note: string | null;
  weight: number;
}

export interface PublicSpinWheelData {
  enabled: boolean;
  title: string;
  subtitle: string;
  max_spins_per_customer: number;
  slices: SpinWheelSlicePublic[];
}

export interface SpinWheelEntry {
  id: string;
  prize_label: string;
  prize_type: SpinPrizeType;
  discount_percent: string;
  reward_note: string | null;
  is_redeemed: boolean;
  created_at: string;
}

export interface SpinWheelEntryAdmin extends SpinWheelEntry {
  customer_email: string;
}

export interface AdminSpinWheelConfig {
  is_enabled: boolean;
  title: string;
  subtitle: string;
  max_spins_per_customer: number;
  slices: SpinWheelSliceAdmin[];
  recent_entries: SpinWheelEntryAdmin[];
}

export interface SpinWheelMyStatus {
  enabled: boolean;
  spins_used: number;
  spins_remaining: number;
  max_spins_per_customer: number;
  prizes: SpinWheelEntry[];
}

export interface SpinDrawResult {
  winning_index: number;
  winning_slice_id: string;
  entry: SpinWheelEntry;
  spins_used: number;
  spins_remaining: number;
}
