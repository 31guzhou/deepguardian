import * as DialogPrimitive from '@radix-ui/react-dialog';
import type { ReactNode } from 'react';

/** W6：手写模态收敛到 Radix Dialog（焦点陷阱/ESC/aria 由原语负责）。 */
export const Dialog = DialogPrimitive.Root;
export const DialogDescription = DialogPrimitive.Description;

interface ContentProps {
  title: string;
  children: ReactNode;
}

export function DialogContent({ title, children }: ContentProps) {
  return (
    <DialogPrimitive.Portal>
      <DialogPrimitive.Overlay
        style={{ position: 'fixed', inset: 0, zIndex: 50, background: 'rgba(6,10,14,0.72)' }}
      />
      <DialogPrimitive.Content
        style={{
          position: 'fixed',
          left: '50%',
          top: '50%',
          transform: 'translate(-50%, -50%)',
          zIndex: 51,
          width: 'min(92vw, 420px)',
          padding: 24,
          background: 'var(--dg-desk-2)',
          border: '1px solid var(--dg-desk-line)',
          borderRadius: 'var(--dg-r)',
        }}
      >
        <DialogPrimitive.Title style={{ fontSize: 15, fontWeight: 600, color: 'var(--dg-desk-text)' }}>
          {title}
        </DialogPrimitive.Title>
        {children}
      </DialogPrimitive.Content>
    </DialogPrimitive.Portal>
  );
}

export const DialogClose = DialogPrimitive.Close;