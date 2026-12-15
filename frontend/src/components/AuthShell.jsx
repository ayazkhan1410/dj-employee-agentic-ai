import AppLayout from './AppLayout'
import { Barcode } from './ShippingLabel'
import { DeliveryScene } from './DeliveryArt'

// Sign-in and sign-up share one layout: copy on the left, the form printed as a shipping label.
export default function AuthShell({ title, lede, band, children }) {
  return (
    <AppLayout>
      <div className="auth">
        <div className="auth-copy">
          <h1 className="display">{title}</h1>
          <p className="lede">{lede}</p>
          <DeliveryScene />
        </div>
        <div className="card label-card auth-card">
          <div className="label-band">
            <span>{band}</span>
            <span>AI Employee</span>
          </div>
          {children}
          <div className="auth-code">
            <Barcode text={band} />
          </div>
        </div>
      </div>
    </AppLayout>
  )
}
