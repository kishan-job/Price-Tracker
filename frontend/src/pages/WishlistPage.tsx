import { Star } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useWishlist } from '../hooks';
import { ProductGrid } from '../components/product/ProductGrid';
import { SectionHeader } from '../components/ui/SectionHeader';
import { Button } from '../components/ui/Button';

export function WishlistPage() {
  const { data, isLoading, isError, refetch } = useWishlist();

  return (
    <div className="space-y-5">
      <SectionHeader
        title={`Wishlist${data?.count ? ` (${data.count})` : ''}`}
        subtitle="Products you starred — buy them anytime or keep an eye on the price."
        action={
          <Button variant="outline" size="sm" onClick={() => refetch()}>
            Refresh
          </Button>
        }
      />
      <ProductGrid
        products={data?.wishlist}
        loading={isLoading}
        error={isError}
        refetch={refetch}
        title="Wishlist"
        noResultsAction={
          <Link to="/store">
            <Button variant="primary" size="sm">
              <Star className="h-4 w-4" /> Browse products
            </Button>
          </Link>
        }
      />
    </div>
  );
}
