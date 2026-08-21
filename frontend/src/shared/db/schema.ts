import Dexie, { Table } from 'dexie';

// ==========================================
// Local Offline Entities
// ==========================================

export interface LocalInvoiceItem {
  productId: string;
  quantity: number;
  unitPrice: number;
  vatPercentage: number;
  lineTotal: number;
}

export interface LocalInvoice {
  id: string; // UUID v4 (generated client-side)
  vendorId: string;
  branchId: string;
  customerId: string;
  invoiceNumber: string;
  status: 'DRAFT' | 'ISSUED' | 'PENDING_PAYMENT' | 'PARTIALLY_PAID' | 'PAID' | 'CANCELLED' | 'OVERDUE';
  subtotal: number;
  taxAmount: number;
  discountAmount: number;
  totalAmount: number;
  items: LocalInvoiceItem[];
  issuedAt?: string;
  dueDate?: string;
  version: number;
  offlineDeviceId: string;
  isSynced: 0 | 1; // IndexedDB indexable boolean (0 = false, 1 = true)
  clientCreatedAt: string;
  clientUpdatedAt: string;
}

export interface LocalCustomer {
  id: string;
  vendorId: string;
  name: string;
  panNumber?: string;
  email?: string;
  phone?: string;
  creditLimit: number;
  isSynced: 0 | 1;
  clientUpdatedAt: string;
}

export interface LocalProduct {
  id: string;
  vendorId: string;
  sku: string;
  name: string;
  unitPrice: number;
  vatPercentage: number;
  isActive: boolean;
  version: number;
  isSynced: 0 | 1;
  clientUpdatedAt: string;
}

// ==========================================
// Offline Mutation Sync Queue
// ==========================================

export type SyncActionType = 
  | 'CREATE_INVOICE' 
  | 'UPDATE_INVOICE' 
  | 'CREATE_CUSTOMER' 
  | 'UPDATE_CUSTOMER';

export interface SyncQueueItem {
  id?: number; // Auto-incremented local ID
  actionType: SyncActionType;
  entityId: string;
  payload: Record<string, unknown>;
  createdAt: string;
  retryCount: number;
  status: 'PENDING' | 'PROCESSING' | 'FAILED';
  lastError?: string;
}

// ==========================================
// Dexie Database Class Definition
// ==========================================

export class InvoiceFlowDatabase extends Dexie {
  invoices!: Table<LocalInvoice, string>;
  customers!: Table<LocalCustomer, string>;
  products!: Table<LocalProduct, string>;
  syncQueue!: Table<SyncQueueItem, number>;

  constructor() {
    super('InvoiceFlowDB');

    // Schema indexing declaration
    this.version(1).stores({
      invoices: 'id, vendorId, customerId, invoiceNumber, status, isSynced, clientCreatedAt',
      customers: 'id, vendorId, name, panNumber, phone, isSynced',
      products: 'id, vendorId, sku, name, isActive, isSynced',
      syncQueue: '++id, actionType, entityId, status, createdAt',
    });
  }
}

export const db = new InvoiceFlowDatabase();

// ==========================================
// Sync Queue Helper Methods
// ==========================================

/**
 * Enqueues a local mutation to be synchronized with the backend once online.
 */
export async function enqueueOfflineAction(
  actionType: SyncActionType,
  entityId: string,
  payload: Record<string, unknown>
): Promise<number> {
  return await db.syncQueue.add({
    actionType,
    entityId,
    payload,
    createdAt: new Date().toISOString(),
    retryCount: 0,
    status: 'PENDING',
  });
}

/**
 * Fetches all pending synchronization mutations in chronological order.
 */
export async function getPendingSyncItems(): Promise<SyncQueueItem[]> {
  return await db.syncQueue
    .where('status')
    .equals('PENDING')
    .sortBy('id');
}

/**
 * Removes or updates a queue item after processing.
 */
export async function markSyncItemCompleted(queueId: number): Promise<void> {
  await db.syncQueue.delete(queueId);
}

export async function markSyncItemFailed(queueId: number, error: string): Promise<void> {
  const item = await db.syncQueue.get(queueId);
  if (item) {
    await db.syncQueue.update(queueId, {
      status: 'FAILED',
      retryCount: item.retryCount + 1,
      lastError: error,
    });
  }
}