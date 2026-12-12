//! `#[derive(Component)]`: constructor injection for the `app_core` container.
//!
//! ```text
//! #[derive(Component)]
//! #[component(provides(dyn TodoItemRepository))]   // optional: interfaces this component can be bound to
//! pub struct InMemoryTodoItemRepository {
//!     #[inject(default)]                           // not injected: Default::default()
//!     store: Arc<RwLock<HashMap<Uuid, TodoItem>>>,
//! }
//!
//! #[derive(Component)]
//! pub struct TodoItemService {
//!     items: Arc<dyn TodoItemRepository>,           // resolved from the container by type
//!     shopping_list: Arc<dyn ShoppingList>,
//! }
//! ```
//!
//! Every field is resolved through `app_core::di::Inject`, which `Arc<T>` and `Lazy<T>` implement, so the
//! macro never has to look inside a field's type.

use proc_macro::TokenStream;
use proc_macro2::TokenStream as TokenStream2;
use quote::quote;
use syn::{
    Attribute, Data, DeriveInput, Field, Fields, Token, Type, parse_macro_input,
    punctuated::Punctuated,
};

#[proc_macro_derive(Component, attributes(component, inject))]
pub fn derive_component(input: TokenStream) -> TokenStream {
    let input = parse_macro_input!(input as DeriveInput);
    expand(&input)
        .unwrap_or_else(syn::Error::into_compile_error)
        .into()
}

fn expand(input: &DeriveInput) -> syn::Result<TokenStream2> {
    let name = &input.ident;
    if !input.generics.params.is_empty() {
        return Err(syn::Error::new_spanned(
            &input.generics,
            "#[derive(Component)] does not support generic types",
        ));
    }
    let Data::Struct(data) = &input.data else {
        return Err(syn::Error::new_spanned(
            name,
            "#[derive(Component)] only supports structs",
        ));
    };

    let construct = match &data.fields {
        Fields::Named(fields) => {
            let inits = fields
                .named
                .iter()
                .map(|field| {
                    let ident = &field.ident;
                    let value = field_value(field)?;
                    Ok(quote!(#ident: #value))
                })
                .collect::<syn::Result<Vec<_>>>()?;
            quote!(Self { #(#inits),* })
        }
        Fields::Unnamed(fields) => {
            let values = fields
                .unnamed
                .iter()
                .map(field_value)
                .collect::<syn::Result<Vec<_>>>()?;
            quote!(Self(#(#values),*))
        }
        Fields::Unit => quote!(Self),
    };

    let upcasts = provided_interfaces(&input.attrs)?
        .into_iter()
        .map(|interface| {
            quote! {
                impl ::app_core::di::Provides<#interface> for #name {
                    fn upcast(self: ::std::sync::Arc<Self>) -> ::std::sync::Arc<#interface> {
                        self
                    }
                }
            }
        });

    Ok(quote! {
        impl ::app_core::di::Component for #name {
            #[allow(unused_variables)]
            fn build(
                resolver: &mut ::app_core::di::Resolver,
            ) -> ::std::result::Result<Self, ::app_core::di::DiError> {
                ::std::result::Result::Ok(#construct)
            }
        }
        #(#upcasts)*
    })
}

fn field_value(field: &Field) -> syn::Result<TokenStream2> {
    let mut use_default = false;
    for attribute in field.attrs.iter().filter(|a| a.path().is_ident("inject")) {
        attribute.parse_nested_meta(|meta| {
            if meta.path.is_ident("default") {
                use_default = true;
                Ok(())
            } else {
                Err(meta.error("expected #[inject(default)]"))
            }
        })?;
    }
    let ty = &field.ty;
    Ok(if use_default {
        quote!(<#ty as ::std::default::Default>::default())
    } else {
        quote!(<#ty as ::app_core::di::Inject>::inject(resolver)?)
    })
}

fn provided_interfaces(attributes: &[Attribute]) -> syn::Result<Vec<Type>> {
    let mut interfaces = Vec::new();
    for attribute in attributes.iter().filter(|a| a.path().is_ident("component")) {
        attribute.parse_nested_meta(|meta| {
            if meta.path.is_ident("provides") {
                let content;
                syn::parenthesized!(content in meta.input);
                interfaces.extend(Punctuated::<Type, Token![,]>::parse_terminated(&content)?);
                Ok(())
            } else {
                Err(meta.error("expected #[component(provides(dyn Trait, ...))]"))
            }
        })?;
    }
    Ok(interfaces)
}
